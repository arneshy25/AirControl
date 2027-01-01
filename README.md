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
2. To try desktop controls, grant that app permission in **Privacy & Security** and restart AirControl with `python -m aircontrol --control`. The permission is called **Accessibility** on macOS 26 and earlier, **Device Control and Data Access** on macOS 27.0–27.2, and **System & App Protection Override** for terminal apps on macOS 27.3 and later.
3. Show an upright hand and press **A** with the preview focused to arm. Press **V** to switch between pointer and volume modes. Press **Q** or **Esc** in the preview to quit, or **Ctrl+C** in the terminal.

Make a fist or take your hand out of frame to disarm immediately. Press **A** again to resume. Move the physical cursor into a primary-screen corner to trigger PyAutoGUI’s fail-safe on the next desktop command.

## Gestures

Hold your palm toward the webcam with your fingers pointing up. The preview is mirrored.

| Mode | Gesture | Action |
| --- | --- | --- |
| Pointer | Extend your index finger | Move the cursor |
| Pointer | Briefly pinch thumb to index, then release | Left-click once on release |
| Pointer | Pinch thumb to index and hold until the preview says **Pinch scroll**. Move your hand while holding | Scroll vertically or horizontally |
| Pointer | Pinch thumb to middle while keeping another finger extended | Right-click once |
| Pointer | Extend index and middle fingers, then move them up or down | Scroll |
| Pointer | Hold an open palm briefly, then swipe horizontally | Switch apps. Swipe right for **Cmd+Tab**, left for **Cmd+Shift+Tab** |
| Volume | Hold an open palm to set your starting position, then move thumb and index closer or farther apart | Lower or raise volume relative to the starting level |
| Either | Close your fist or remove your hand | Disarm |

For pinch scrolling, point at the area you want to scroll before pinching and keep another finger extended so AirControl can distinguish the pinch from a fist. The first direction you move sets the scroll axis for that hold. Release and pinch again to change axes. Sideways scrolling requires a view that can scroll horizontally, such as a wide spreadsheet. After an open-palm swipe, leave the open pose before starting another. Keep another finger extended while adjusting volume. Switching apps may move keyboard focus away from the preview.

| Option | Effect |
| --- | --- |
| `--camera 1` | Select camera index 1. The default is 0 |
| `--smoothing 0.18` | Steady small cursor movements with more filtering. Larger values respond faster. Valid range is above 0 through 1 |
| `--sensitivity 1.3` | Increase cursor and scroll gain. Valid range is 0.5–2 |
| `--debounce 4` | Require four consistent frames before acting. Valid range is 1–10 |

## Architecture and tests

OpenCV acquires and mirrors each frame. MediaPipe estimates landmarks. A pure Python classifier and controller translate those landmarks into commands. The macOS adapter dispatches them through PyAutoGUI or the system volume control. [Architecture, tradeoffs, and the live test checklist](docs/architecture.md).

```sh
python -m unittest discover -s tests -v
```

The unit tests use synthetic hand landmarks and exercise gesture classification, state transitions, output gating, and camera-loop cleanup. GitHub Actions runs the tests on Linux and macOS and checks that the pinned vision stack can initialize on macOS.

### Runtime limits

AirControl targets one upright hand and the primary display. Tracking can degrade with occlusion, side-on hands, backlighting, or motion blur. Some external audio outputs do not expose a writable macOS volume setting. Frames stay in memory and the app does not record or upload them. Cursor movement and left-click have been tried on a Mac. Gesture accuracy and latency have yet to be measured.
