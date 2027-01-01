"""Landmark geometry and temporal filtering without camera or OS dependencies."""
from dataclasses import dataclass
from math import hypot

Point = tuple[float, float]
FINGERTIPS = (8, 12, 16, 20)


def distance(a: Point, b: Point, aspect: float = 1.0) -> float:
    return hypot((a[0] - b[0]) * aspect, a[1] - b[1])


def pinch_ratio(points: list[Point], tip: int = 8, aspect: float = 1.0) -> float:
    palm = max(distance(points[0], points[9], aspect), 1e-6)
    return distance(points[4], points[tip], aspect) / palm


def classify(points: list[Point], aspect: float = 1.0, previous: str = "idle") -> str:
    """Classify one upright, front-facing hand using 21 normalized landmarks."""
    extended = tuple(points[tip][1] < points[tip - 2][1] for tip in FINGERTIPS)
    if not any(extended):
        return "pause"

    left_limit = 0.34 if previous == "left_click" else 0.25
    right_limit = 0.34 if previous == "right_click" else 0.25
    left = pinch_ratio(points, 8, aspect)
    right = pinch_ratio(points, 12, aspect)
    if previous == "left_click" and left < left_limit:
        return previous
    if previous == "right_click" and right < right_limit:
        return previous
    if left < left_limit and left <= right:
        return "left_click"
    if right < right_limit:
        return "right_click"
    if extended == (True, True, False, False):
        return "scroll"
    if extended == (True, False, False, False):
        return "move"
    if all(extended):
        return "open"
    return "idle"


@dataclass
class Debouncer:
    frames: int = 3
    candidate: str = "idle"
    count: int = 0
    stable: str = "idle"

    def update(self, gesture: str) -> tuple[str, bool]:
        if gesture != self.candidate:
            self.candidate = gesture
            self.count = 1
        else:
            self.count = min(self.count + 1, self.frames)
        previous = self.stable
        if self.count >= self.frames:
            self.stable = gesture
        return self.stable, self.stable != previous


@dataclass
class Smoother:
    alpha: float = 0.25
    value: Point | None = None

    def update(self, point: Point, alpha: float | None = None) -> Point:
        if self.value is None:
            self.value = point
        else:
            x, y = self.value
            gain = self.alpha if alpha is None else alpha
            self.value = (x + gain * (point[0] - x), y + gain * (point[1] - y))
        return self.value

    def reset(self) -> None:
        self.value = None


class CursorSmoother:
    """Use stronger filtering at rest and less during deliberate movement."""

    def __init__(self, alpha: float):
        self.filter = Smoother(alpha)
        self.pause()

    def pause(self) -> None:
        self.previous: tuple[Point, float] | None = None
        self.speed = 0.0

    def reset(self) -> None:
        self.filter.reset()
        self.pause()

    def update(self, point: Point, now: float) -> Point:
        elapsed = 1 / 30
        if self.previous is not None:
            last_point, last_time = self.previous
            elapsed = min(1 / 15, max(1 / 120, now - last_time))
            velocity = distance(last_point, point) / elapsed
            self.speed += (1 - 0.5 ** (elapsed * 30)) * (velocity - self.speed)
        self.previous = point, now
        motion = min(1.0, max(0.0, (self.speed - 0.18) / 1.4))
        base = self.filter.alpha
        gain = base + (1 - base) * 0.75 * motion
        return self.filter.update(point, 1 - (1 - gain) ** (elapsed * 30))


def screen_point(p: Point, width: int, height: int, margin: float = 0.15) -> tuple[int, int]:
    def axis(value: float, size: int) -> int:
        return round(max(0, min(1, (value - margin) / (1 - 2 * margin))) * (size - 1))

    return axis(p[0], width), axis(p[1], height)
