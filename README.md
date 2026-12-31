# AirControl

Control your Mac with one hand and a webcam. AirControl tracks 21 hand landmarks on-device and turns gestures into cursor movement, clicks, scrolling, app switching, and volume changes. The preview shows the tracked landmarks, gesture stability, mode, and live FPS.

[![Tests](https://github.com/arneshy25/AirControl/actions/workflows/tests.yml/badge.svg)](https://github.com/arneshy25/AirControl/actions/workflows/tests.yml)

## Run on macOS

Use Python 3.11 and a built-in or USB webcam.

```sh
git clone https://github.com/arneshy25/AirControl.git
cd AirControl
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m aircontrol
```

1. Grant **Camera** access to the app launching Python, such as Terminal or VS Code, in **System Settings → Privacy & Security**. The default launch opens a preview with desktop input disabled.
2. To try desktop controls, grant that app **Accessibility** access and restart AirControl with `python -m aircontrol --control`.
3. Show an upright hand and press **A** with the preview focused to arm. Press **V** to switch between pointer and volume modes. Press **Q** or **Esc** in the preview to quit, or **Ctrl+C** in the terminal.

Make a fist or take your hand out of frame to disarm immediately. Press **A** again to resume. Move the physical cursor into a primary-screen corner to trigger PyAutoGUI’s fail-safe on the next desktop command.

## Gestures

Hold your palm toward the webcam with your fingers pointing up. The preview is mirrored.

| Mode | Gesture | Action |
| --- | --- | --- |
| Pointer | Extend your index finger | Move the cursor |
| Pointer | Pinch thumb to index while keeping another finger extended | Left-click once |
| Pointer | Pinch thumb to middle while keeping another finger extended | Right-click once |
| Pointer | Extend index and middle fingers, then move them up or down | Scroll |
| Pointer | Hold an open palm briefly, then swipe horizontally | Switch apps. Swipe right for **Cmd+Tab**, left for **Cmd+Shift+Tab** |
| Volume | Hold an open palm to set your starting position, then move thumb and index closer or farther apart | Lower or raise volume relative to the starting level |
| Either | Close your fist or remove your hand | Disarm |

Release each pinch before clicking again. After a swipe, leave the open-palm pose before starting another. Keep another finger extended while adjusting volume so the pose stays distinct from a fist. Switching apps may move keyboard focus away from the preview.

| Option | Effect |
| --- | --- |
| `--camera 1` | Select camera index 1. The default is 0 |
| `--smoothing 0.4` | Make the pointer respond faster. Valid range is above 0 through 1 |
| `--sensitivity 1.3` | Increase cursor and scroll gain. Valid range is 0.5–2 |
| `--debounce 4` | Require four consistent frames before acting. Valid range is 1–10 |

## Architecture and tests

OpenCV acquires and mirrors each frame. MediaPipe estimates landmarks. A pure Python classifier and controller translate those landmarks into commands. The macOS adapter dispatches them through PyAutoGUI or the system volume control. [Architecture, tradeoffs, and the live test checklist](docs/architecture.md).

```sh
python -m unittest discover -s tests -v
```

The unit tests use synthetic hand landmarks and exercise gesture classification, state transitions, output gating, and camera-loop cleanup. GitHub Actions runs the tests on Linux and macOS and checks that the pinned vision stack can initialize on macOS.

### Runtime limits

AirControl targets one upright hand and the primary display. Tracking can degrade with occlusion, side-on hands, backlighting, or motion blur. Some external audio outputs do not expose a writable macOS volume setting. Frames stay in memory and the app does not record or upload them. Live camera behavior, real-world accuracy, and latency are pending hardware validation.
