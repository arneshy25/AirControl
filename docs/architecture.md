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
| `aircontrol/desktop.py` | Accessibility check, PyAutoGUI actions, Quartz pixel scrolling, fail-safe, and macOS volume integration |

Pinches use a larger release threshold than their activation threshold. A brief index pinch produces one click on confirmed release. Holding starts pixel scrolling based on palm movement and locks to the first dominant axis. A dead band damps small motion, and release ends the scroll without a click. Two-finger scrolling still uses fingertip displacement. Cursor smoothing adjusts to frame timing and hand speed, damping small movements while following faster movements more closely. App switching requires lateral displacement within a time window and allows one switch per open-palm pose. Volume starts from the current system level and rate-limits updates.

The controller requires explicit arming. Tracking loss and a fist immediately clear gesture history and disarm. Pointer outputs resume only after re-arming. The app processes and discards frames locally.

## Live acceptance checklist

Run through these checks on the Mac with two applications open and a scrollable test window.

| Check | Expected result |
| --- | --- |
| Launch preview and try gestures | Landmarks, stable frame count, and FPS update without moving the desktop |
| Enable control, arm, point at several screen regions | Cursor reaches the primary screen edges smoothly |
| Quickly pinch and release thumb to index. Repeat with thumb to middle | Exactly one left-click or right-click per pinch |
| Point over a document, hold an index pinch, and move vertically | Smooth vertical scrolling. Releasing produces no click |
| Point over a wide spreadsheet, hold an index pinch, and move sideways | Horizontal scrolling. Release and re-pinch to choose a new axis |
| Move two extended fingers in each direction | Scroll follows the movement and stops when the hand stops |
| Swipe left and right, then hold the final pose | One app switch per swipe |
| Open a palm in volume mode, then open and close the thumb–index gap | System volume changes smoothly from the starting level |
| Make a fist, then repeat by leaving the frame | Control stops immediately and stays off until manually re-armed |
| Trigger the screen-corner fail-safe and relaunch | Session stops and the next session starts disarmed |

Record a short demo only after these checks pass. Collect FPS from the preview under real use and label the Mac model, camera resolution, lighting, and duration if publishing measurements.
