# AirControl
A local-first webcam gesture controller for macOS. A modular computer vision prototype with normalized landmark geometry, temporal debouncing and exponential cursor smoothing.

## Setup
Use Python 3.11 (dependency compatibility on your Mac still needs verification).
```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -q
python -m aircontrol
```
Allow Camera access in System Settings > Privacy & Security. For actual controls, grant Accessibility access to the terminal or IDE launching Python, then run `python -m aircontrol --control`. Press A in the preview to arm/disarm. Q or Escape exits when the preview has focus. Moving the mouse to a screen corner triggers PyAutoGUI's fail-safe. Keep the keyboard available. Losing tracking or making a fist disarms controls. No footage is saved or transmitted by the application.

## Gestures
- Index finger extended: cursor movement.
- Thumb/index pinch: left-click; thumb/middle pinch: right-click (other fingers must not all be folded).
- Index and middle extended: vertical scroll.
- Fist: disarm.
- Open hand: idle/open indication.

## Architecture
```mermaid
flowchart LR
 Camera --> MediaPipe --> Landmarks --> Classifier --> Debouncer --> SafetyGate --> OSControls
 Landmarks --> Overlay
 Classifier --> Overlay
 SafetyGate --> Smoother --> Cursor
```
Pure gesture functions are isolated from camera and OS integration. The current classifier assumes an upright, front-facing hand; rotation robustness and calibration are future work.

## Status
Prototype: cursor, click, scroll, safety gate, overlay and FPS. Unit tests cover core logic; webcam and macOS integration remain unverified. Volume and application switching are planned, not implemented. No performance or accuracy claims are made until local measurements are collected.
