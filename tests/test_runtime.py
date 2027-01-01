import sys
from contextlib import redirect_stderr
from io import StringIO
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import MagicMock, patch

from aircontrol.__main__ import WINDOW, main
from aircontrol.controller import Command
from aircontrol.desktop import MacDesktop


class RuntimeTests(TestCase):
    def setUp(self):
        self.camera = MagicMock()
        self.cv = MagicMock()
        self.cv.VideoCapture.return_value = self.camera
        self.cv.WINDOW_NORMAL = 0
        self.mp = MagicMock()

    def test_unavailable_camera_is_released(self):
        self.camera.isOpened.return_value = False
        with patch.dict(sys.modules, cv2=self.cv, mediapipe=self.mp), redirect_stderr(StringIO()):
            self.assertEqual(main(["--camera", "2"]), 1)
        self.cv.VideoCapture.assert_called_once_with(2)
        self.camera.release.assert_called_once()
        self.cv.namedWindow.assert_not_called()

    def test_frame_failure_closes_camera_and_window(self):
        self.camera.read.return_value = False, None
        with patch.dict(sys.modules, cv2=self.cv, mediapipe=self.mp), redirect_stderr(StringIO()):
            self.assertEqual(main([]), 1)
        self.camera.release.assert_called_once()
        self.cv.destroyAllWindows.assert_called_once()

    def test_preview_quit_works_without_desktop_import(self):
        frame = SimpleNamespace(shape=(480, 640, 3))
        self.camera.read.return_value = True, frame
        self.cv.flip.return_value = frame
        self.cv.getTextSize.return_value = ((40, 10), 0)
        self.cv.waitKey.return_value = ord("q")
        tracker = self.mp.solutions.hands.Hands.return_value.__enter__.return_value
        tracker.process.return_value = SimpleNamespace(multi_hand_landmarks=[])
        with patch.dict(sys.modules, cv2=self.cv, mediapipe=self.mp, pyautogui=None):
            self.assertEqual(main([]), 0)
        self.cv.imshow.assert_called_once_with(WINDOW, frame)
        self.camera.release.assert_called_once()
        self.cv.destroyAllWindows.assert_called_once()

    def test_desktop_routes_actions_and_checks_volume_failsafe(self):
        desktop = MacDesktop.__new__(MacDesktop)
        desktop.mouse = MagicMock()
        with patch.object(desktop, "_volume_script", return_value="48") as script:
            desktop.execute(Command("switch_app", (-1,)))
            desktop.mouse.hotkey.assert_called_once_with("command", "shift", "tab")
            self.assertEqual(desktop.execute(Command("read_volume")), 48)
            desktop.execute(Command("volume", (50,)))
            script.assert_called_with("set volume output volume 50")
            desktop.mouse.failSafeCheck.side_effect = RuntimeError("fail-safe")
            with self.assertRaises(RuntimeError):
                desktop.execute(Command("volume", (55,)))
            self.assertEqual(script.call_count, 2)

    def test_native_scroll_posts_pixel_deltas_at_cursor(self):
        desktop = MacDesktop.__new__(MacDesktop)
        desktop.mouse = MagicMock()
        desktop.mouse.position.return_value = (205, 240)
        desktop.quartz = MagicMock()
        quartz = desktop.quartz
        event = quartz.CGEventCreateScrollWheelEvent2.return_value
        desktop.execute(Command("scroll_pixels", (12, -8)))
        desktop.mouse.failSafeCheck.assert_called_once()
        quartz.CGEventCreateScrollWheelEvent2.assert_called_once_with(
            None, quartz.kCGScrollEventUnitPixel, 2, -8, -12, 0
        )
        quartz.CGEventSetLocation.assert_called_once_with(event, (205, 240))
        quartz.CGEventPost.assert_called_once_with(quartz.kCGHIDEventTap, event)
