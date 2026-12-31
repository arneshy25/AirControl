# Architecture

```mermaid
flowchart TD
    Camera["OpenCV frame capture"] --> Tracking["MediaPipe Hands"]
    Tracking --> Controller["Gesture controller"]
    Tracking --> Preview["Landmark preview"]
    Keyboard["Arm and mode keys"] --> Controller
    Controller --> Preview
    Controller --> Command["Desktop command"]
    Command --> Adapter["macOS adapter"]
    Adapter --> Input["Pointer and keyboard"]
    Adapter --> Volume["System volume"]
```

| Component | Role |
| --- | --- |
| `aircontrol/__main__.py` | CLI, webcam loop, preview, FPS, and camera cleanup |
| `aircontrol/gestures.py` | Aspect-corrected pinch distances, pose classification, debouncing, and cursor smoothing |
| `aircontrol/controller.py` | Arming, mode selection, gesture history, and conversion to desktop commands |
| `aircontrol/desktop.py` | Accessibility check, PyAutoGUI actions, fail-safe, and macOS volume integration |

Clicks use a larger pinch release threshold than their activation threshold and fire once per confirmed pose. Continuous movement uses exponential smoothing, and scroll accumulates displacement from both extended fingertips. App switching requires lateral displacement within a time window and allows one switch per open-palm pose. Volume starts from the current system level and rate-limits updates. The frame count in the overlay reflects pose stability, while MediaPipe’s internal detection and tracking thresholds determine landmark acceptance.

The controller requires explicit arming. Tracking loss and a fist immediately clear gesture history and disarm. Pointer outputs resume only after re-arming. The app processes and discards frames locally.

## Live acceptance checklist

Run through these checks on the Mac with two applications open and a scrollable test window.

| Check | Expected result |
| --- | --- |
| Launch preview and try gestures | Landmarks, stable frame count, and FPS update without moving the desktop |
| Enable control, arm, point at several screen regions | Cursor reaches the primary screen edges smoothly |
| Hold each pinch, release, and repeat | Exactly one click per pinch |
| Move two extended fingers in each direction | Scroll follows the movement and stops when the hand stops |
| Swipe left and right, then hold the final pose | One app switch per swipe |
| Open a palm in volume mode, then open and close the thumb–index gap | System volume changes smoothly from the starting level |
| Make a fist, then repeat by leaving the frame | Control stops immediately and stays off until manually re-armed |
| Trigger the screen-corner fail-safe and relaunch | Session stops and the next session starts disarmed |

Record a short demo only after these checks pass. Collect FPS from the preview under real use and label the Mac model, camera resolution, lighting, and duration if publishing measurements.
