"""macOS command adapter, loaded only for desktop-control sessions."""
import ctypes
import subprocess

from .controller import Command


class MacDesktop:
    def __init__(self):
        import pyautogui
        import Quartz

        accessibility = ctypes.CDLL(
            "/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices"
        )
        is_trusted = accessibility.AXIsProcessTrusted
        is_trusted.argtypes = []
        is_trusted.restype = ctypes.c_bool
        if not is_trusted():
            raise RuntimeError(
                "Grant Accessibility access to the app launching Python in "
                "System Settings > Privacy & Security. Look for Accessibility, Device Control "
                "and Data Access, or System & App Protection Override, then relaunch."
            )
        self.mouse = pyautogui
        self.quartz = Quartz
        self.mouse.FAILSAFE = True
        self.mouse.PAUSE = 0.01
        self.screen = tuple(self.mouse.size())

    def execute(self, command: Command) -> int | None:
        # Check the fail-safe for native events as well as PyAutoGUI commands.
        self.mouse.failSafeCheck()
        match command.name:
            case "move":
                self.mouse.moveTo(*command.values, _pause=False)
            case "left_click" | "right_click":
                self.mouse.click(button=command.name.split("_")[0])
            case "scroll":
                self.mouse.scroll(*command.values)
            case "scroll_pixels":
                horizontal, vertical = command.values
                quartz = self.quartz
                event = quartz.CGEventCreateScrollWheelEvent2(
                    None, quartz.kCGScrollEventUnitPixel, 2, vertical, -horizontal, 0
                )
                if event is None:
                    raise RuntimeError("Could not create a macOS scroll event.")
                quartz.CGEventSetLocation(event, tuple(self.mouse.position()))
                quartz.CGEventPost(quartz.kCGHIDEventTap, event)
            case "switch_app":
                keys = ("command", "tab") if command.values[0] > 0 else ("command", "shift", "tab")
                self.mouse.hotkey(*keys)
            case "read_volume":
                return int(self._volume_script("output volume of (get volume settings)"))
            case "volume":
                self._volume_script(f"set volume output volume {command.values[0]}")
        return None

    @staticmethod
    def _volume_script(script: str) -> str:
        result = subprocess.run(
            ["/usr/bin/osascript", "-e", script],
            check=True,
            capture_output=True,
            text=True,
            timeout=1,
        )
        return result.stdout.strip()
