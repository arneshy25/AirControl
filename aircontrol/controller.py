"""Convert landmark frames into commands without performing desktop input."""
from dataclasses import dataclass

from .gestures import CursorSmoother, Debouncer, Point, Smoother, classify, pinch_ratio, screen_point

PINCH_HOLD_SECONDS = 0.25


class IndexPinch:
    """Track a tap or a scrolling hold, with one scroll axis per hold."""

    def __init__(self, now: float):
        self.started_at = now
        self.released_at: float | None = None
        self.scrolling = False
        self.axis: int | None = None
        self.anchor: Point | None = None
        self.filter = Smoother(0.55)

    def update(self, point: Point, now: float, sensitivity: float) -> tuple[int, int] | None:
        if self.released_at is not None:
            self.released_at = None
            self.anchor = None
            self.filter.reset()
        if now - self.started_at < PINCH_HOLD_SECONDS:
            return None
        self.scrolling = True
        point = self.filter.update(point)
        if self.anchor is None:
            self.anchor = point
            return None

        dx, dy = point[0] - self.anchor[0], point[1] - self.anchor[1]
        if self.axis is None:
            if max(abs(dx), abs(dy)) < 0.012:
                return None
            self.axis = 0 if abs(dx) > abs(dy) else 1

        delta = (dx, dy)[self.axis]
        # Retain a small dead band so stationary landmark jitter does not scroll.
        travel = max(0.0, abs(delta) - 0.0045)
        gain = 1600 * sensitivity
        pixels = min(100, int(travel * gain))
        if not pixels:
            return None
        signed_pixels = pixels if delta > 0 else -pixels
        # Drop excess travel on a sudden jump instead of queueing more scrolling.
        next_anchor = point[self.axis]
        if pixels < 100:
            next_anchor -= delta - signed_pixels / gain
        if self.axis == 0:
            self.anchor = next_anchor, self.anchor[1]
            return signed_pixels, 0
        self.anchor = self.anchor[0], next_anchor
        return 0, -signed_pixels


@dataclass(frozen=True)
class Command:
    name: str
    values: tuple[int, ...] = ()


class Controller:
    def __init__(self, smoothing: float = 0.25, sensitivity: float = 1.0, frames: int = 3):
        self.armed = False
        self.volume_mode = False
        self.sensitivity = sensitivity
        self.debounce = Debouncer(frames)
        self.smoother = CursorSmoother(smoothing)
        self.raw = "no hand"
        self._reset_motion()

    def _reset_motion(self) -> None:
        self.smoother.reset()
        self.index_pinch: IndexPinch | None = None
        self.scroll_y: float | None = None
        self.swipe_origin: tuple[float, Point] | None = None
        self.swipe_fired = False
        self.volume_origin: tuple[float, int] | None = None
        self.last_volume: int | None = None
        self.last_volume_at = float("-inf")

    def disarm(self) -> None:
        self.armed = False
        self.debounce = Debouncer(self.debounce.frames)
        self._reset_motion()

    def arm(self) -> bool:
        if self.raw in ("no hand", "pause", "left_click", "right_click"):
            return False
        self.disarm()
        self.armed = True
        return True

    def toggle_mode(self) -> None:
        self.volume_mode = not self.volume_mode
        self.debounce = Debouncer(self.debounce.frames)
        self._reset_motion()

    def update(
        self,
        points: list[Point] | None,
        now: float,
        screen: tuple[int, int],
        aspect: float = 1.0,
        volume: int | None = None,
    ) -> Command | None:
        if points is None:
            self.raw = "no hand"
            self.disarm()
            return None
        self.raw = classify(points, aspect, self.raw)
        if self.raw == "pause":
            self.disarm()
            return None

        if self.volume_mode:
            # An open palm engages volume. Once engaged, pinching stays in volume mode.
            pose = "volume" if self.raw == "open" or self.volume_origin is not None else "idle"
        else:
            pose = self.raw
        stable, changed = self.debounce.update(pose)

        if pose != "move":
            self.smoother.pause()
        if pose != "scroll":
            self.scroll_y = None
        if pose != "open":
            self.swipe_origin = None
            if stable != "open":
                self.swipe_fired = False
        if not self.armed:
            return None

        if not self.volume_mode:
            if pose == "left_click":
                if self.debounce.count < self.debounce.frames:
                    return None
                if self.index_pinch is None:
                    self.index_pinch = IndexPinch(now)
                palm_x, palm_y = points[9]
                scroll = self.index_pinch.update((palm_x * aspect, palm_y), now, self.sensitivity)
                return Command("scroll_pixels", scroll) if scroll else None
            if self.index_pinch is not None:
                pinch = self.index_pinch
                if pinch.released_at is None:
                    pinch.released_at = now
                if stable == "left_click" or pose != stable:
                    return None
                self.index_pinch = None
                is_tap = pinch.released_at - pinch.started_at < PINCH_HOLD_SECONDS
                if is_tap and not pinch.scrolling and pose != "right_click":
                    return Command("left_click")

        if pose != stable:
            return None
        if pose == "move":
            width, height = screen
            margin = min(0.35, max(0.02, 0.5 - 0.35 / self.sensitivity))
            point = self.smoother.update(points[8], now)
            x, y = screen_point(point, width, height, margin)
            return Command("move", (max(1, min(width - 2, round(x))),
                                    max(1, min(height - 2, round(y)))))
        if changed and pose == "right_click":
            return Command("right_click")
        if pose == "scroll":
            return self._scroll((points[8][1] + points[12][1]) / 2)
        if pose == "open":
            return self._swipe(points[9], now)
        if pose == "volume":
            return self._volume(pinch_ratio(points, 8, aspect), now, volume)
        return None

    def _scroll(self, y: float) -> Command | None:
        if self.scroll_y is None:
            self.scroll_y = y
            return None
        step = 0.035 / self.sensitivity
        ticks = int((self.scroll_y - y) / step)
        if ticks:
            ticks = max(-5, min(5, ticks))
            self.scroll_y -= ticks * step
            # Drop excess displacement on a jump so it cannot scroll after stopping.
            if abs(self.scroll_y - y) >= step:
                self.scroll_y = y
            return Command("scroll", (ticks,))
        return None

    def _swipe(self, point: Point, now: float) -> Command | None:
        if self.swipe_fired:
            return None
        if self.swipe_origin is None or now - self.swipe_origin[0] > 0.45:
            self.swipe_origin = now, point
            return None
        _, (start_x, start_y) = self.swipe_origin
        dx, dy = point[0] - start_x, point[1] - start_y
        if abs(dx) >= 0.18 and abs(dx) >= 1.6 * abs(dy):
            self.swipe_fired = True
            return Command("switch_app", (1 if dx > 0 else -1,))
        return None

    def _volume(self, ratio: float, now: float, volume: int | None) -> Command | None:
        if self.volume_origin is None:
            if volume is None:
                return Command("read_volume")
            self.volume_origin = ratio, volume
            self.last_volume = volume
            return None
        start_ratio, start_volume = self.volume_origin
        target = max(0, min(100, round(start_volume + 120 * (ratio - start_ratio))))
        if self.last_volume is not None and abs(target - self.last_volume) < 3 and target not in (0, 100):
            return None
        if target == self.last_volume or now - self.last_volume_at < 0.15:
            return None
        self.last_volume = target
        self.last_volume_at = now
        return Command("volume", (target,))
