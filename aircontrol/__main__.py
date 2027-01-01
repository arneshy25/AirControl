"""Track one hand with a webcam and optionally control the macOS desktop."""
import argparse
import subprocess
import sys
import time

from .controller import Controller

WINDOW = "AirControl"
LABELS = {
    "move": "Point",
    "scroll": "Two fingers",
    "left_click": "Index pinch",
    "right_click": "Middle pinch",
    "open": "Open palm",
    "pause": "Fist",
    "idle": "Neutral",
    "no hand": "No hand",
}


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--control", action="store_true", help="Enable arming with A (macOS)")
    parser.add_argument("--camera", type=int, default=0, help="OpenCV camera index (default: 0)")
    parser.add_argument("--smoothing", type=float, default=0.25, help="Base pointer responsiveness, (0, 1]")
    parser.add_argument("--sensitivity", type=float, default=1, help="Cursor and scroll gain, 0.5–2")
    parser.add_argument("--debounce", type=int, default=3, help="Consecutive frames, 1–10")
    args = parser.parse_args(argv)
    if args.camera < 0:
        parser.error("camera index must be nonnegative")
    if not 0 < args.smoothing <= 1:
        parser.error("smoothing must be in (0, 1]")
    if not 0.5 <= args.sensitivity <= 2:
        parser.error("sensitivity must be between 0.5 and 2")
    if not 1 <= args.debounce <= 10:
        parser.error("debounce must be between 1 and 10")
    return args


def draw_preview(cv, frame, controller, fps, status, control_enabled):
    height, width = frame.shape[:2]
    text = (236, 239, 244)
    muted = (172, 183, 198)
    accent = (143, 224, 111) if controller.armed else (94, 191, 244)
    dark = (37, 29, 25)
    cv.rectangle(frame, (0, 0), (width, 92), dark, -1)
    cv.rectangle(frame, (0, 90), (width, 92), accent, -1)
    cv.rectangle(frame, (0, height - 29), (width, height), dark, -1)
    font = cv.FONT_HERSHEY_SIMPLEX
    scale = min(1.0, width / 570)
    if controller.armed:
        state = "ARMED"
    elif control_enabled:
        state = "DISARMED"
    else:
        state = "PREVIEW"
    mode = "VOLUME" if controller.volume_mode else "POINTER"
    cv.putText(frame, "AirControl", (14, 32), font, 0.88 * scale, text, 2, cv.LINE_AA)
    cv.putText(frame, f"{state} / {mode}", (14, 61), font, 0.55 * scale, accent, 1, cv.LINE_AA)
    stats = f"{fps:4.0f} FPS"
    stats_width = cv.getTextSize(stats, font, 0.55 * scale, 1)[0][0]
    cv.putText(frame, stats, (width - stats_width - 14, 31), font, 0.55 * scale, muted, 1)
    debounce = controller.debounce
    pose = LABELS[controller.raw]
    if controller.index_pinch is not None and controller.raw == "left_click":
        if controller.index_pinch.scrolling:
            pose = "Pinch scroll - move hand, release to stop"
        else:
            pose = "Pinch - release to click or hold to scroll"
    elif controller.raw not in ("no hand", "pause"):
        pose += f"  [{debounce.count}/{debounce.frames} frames]"
    cv.putText(frame, pose, (14, 82), font, 0.45 * scale, text, 1, cv.LINE_AA)
    keys = "A  Arm/disarm    V  Mode    Q  Quit" if control_enabled else "V  Mode    Q  Quit"
    cv.putText(frame, keys, (14, height - 9), font, 0.45 * scale, muted, 1, cv.LINE_AA)
    if status:
        cv.putText(frame, status, (14, height - 41), font, 0.5 * scale, text, 2, cv.LINE_AA)


def run(args) -> int:
    if args.control and sys.platform != "darwin":
        raise RuntimeError("Desktop control requires macOS. Run without --control for preview.")
    try:
        import cv2
        import mediapipe as mp

        desktop = None
        if args.control:
            from .desktop import MacDesktop

            desktop = MacDesktop()
    except ImportError as error:
        raise RuntimeError("Install the runtime packages with python -m pip install -r requirements.txt.") from error

    controller = Controller(args.smoothing, args.sensitivity, args.debounce)
    camera = cv2.VideoCapture(args.camera)
    screen = desktop.screen if desktop else (1920, 1080)
    previous_time = None
    fps = 0.0
    volume = None
    status = ""
    status_until = 0.0
    window_open = False
    try:
        if not camera.isOpened():
            raise RuntimeError(f"Camera {args.camera} unavailable. Check Camera permissions or try another index.")
        cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
        window_open = True
        hands_api = mp.solutions.hands
        with hands_api.Hands(
            max_num_hands=1, min_detection_confidence=0.65, min_tracking_confidence=0.65
        ) as hands:
            while True:
                ok, frame = camera.read()
                if not ok:
                    raise RuntimeError("Camera stopped returning frames. Controls disarmed.")
                frame = cv2.flip(frame, 1)
                result = hands.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                points = None
                if result.multi_hand_landmarks:
                    hand = result.multi_hand_landmarks[0]
                    mp.solutions.drawing_utils.draw_landmarks(frame, hand, hands_api.HAND_CONNECTIONS)
                    points = [(landmark.x, landmark.y) for landmark in hand.landmark]

                now = time.monotonic()
                if previous_time is not None:
                    instantaneous = 1 / max(now - previous_time, 1e-6)
                    fps = 0.9 * fps + 0.1 * instantaneous
                previous_time = now
                height, width = frame.shape[:2]
                command = controller.update(points, now, screen, width / height, volume)
                if not controller.armed:
                    volume = None
                if desktop and command:
                    try:
                        value = desktop.execute(command)
                    except desktop.mouse.FailSafeException:
                        print("AirControl stopped by the screen-corner fail-safe.")
                        return 0
                    except (subprocess.SubprocessError, ValueError) as error:
                        controller.disarm()
                        print(f"AirControl disarmed after a volume error: {error}", file=sys.stderr)
                        status, status_until = "Volume unavailable. Controls disarmed.", now + 3
                    else:
                        if command.name == "read_volume":
                            volume = value
                        elif command.name == "volume":
                            status, status_until = f"Volume {command.values[0]}%", now + 1
                        elif command.name == "switch_app":
                            status, status_until = "Switched application", now + 1
                draw_preview(cv2, frame, controller, fps, status if now < status_until else "", bool(desktop))
                cv2.imshow(WINDOW, frame)
                key = cv2.waitKey(1) & 255
                if key in (ord("q"), ord("Q"), 27):
                    return 0
                try:
                    visible = cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE)
                except cv2.error:
                    return 0
                if visible == 0:
                    return 0
                if key in (ord("v"), ord("V")):
                    controller.toggle_mode()
                    volume = None
                if key in (ord("a"), ord("A")) and desktop:
                    if controller.armed:
                        controller.disarm()
                    elif not controller.arm():
                        status, status_until = "Show an open hand before arming.", now + 2
    finally:
        controller.disarm()
        camera.release()
        if window_open:
            cv2.destroyAllWindows()


def main(argv=None) -> int:
    args = parse_args(argv)
    try:
        return run(args)
    except KeyboardInterrupt:
        return 0
    except RuntimeError as error:
        print(f"AirControl: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
