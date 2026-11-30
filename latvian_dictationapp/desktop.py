"""Desktop integration: global hotkey and typing text into the focused app.

Windows and Ubuntu X11: pynput handles both.
Ubuntu Wayland (default on 22.04/24.04): apps may not grab global keys or type
into other windows. There the hotkey is a GNOME custom shortcut that runs
`Latvian-Dictationapp --toggle` (set up by scripts/setup_ubuntu.sh), and the
text is pasted with `wtype`/`ydotool` when installed, otherwise left on the
clipboard with a notification.
"""
from __future__ import annotations

import logging
import os
import shutil
import subprocess
import sys
import time
from collections.abc import Callable

log = logging.getLogger(__name__)


def is_wayland() -> bool:
    return sys.platform.startswith("linux") and (
        os.environ.get("XDG_SESSION_TYPE") == "wayland" or bool(os.environ.get("WAYLAND_DISPLAY")))


class GlobalHotkey:
    def __init__(self, combo: str, callback: Callable[[], None]) -> None:
        self.combo = combo
        self.callback = callback
        self._listener = None
        self.error = ""

    def start(self) -> bool:
        if is_wayland():
            self.error = "Wayland: use the GNOME shortcut (Latvian-Dictationapp --toggle)"
            return False
        try:
            from pynput import keyboard
            self._listener = keyboard.GlobalHotKeys({self.combo: self.callback})
            self._listener.daemon = True
            self._listener.start()
            return True
        except Exception as e:  # noqa: BLE001
            self.error = str(e)
            log.warning("global hotkey unavailable: %s", e)
            return False

    def stop(self) -> None:
        if self._listener:
            self._listener.stop()
            self._listener = None


def send_paste() -> bool:
    """Send Ctrl+V to the focused window. Returns False if it could not be sent."""
    if is_wayland():
        for tool, args in (("wtype", ["-M", "ctrl", "v", "-m", "ctrl"]),
                           ("ydotool", ["key", "29:1", "47:1", "47:0", "29:0"])):
            if shutil.which(tool):
                try:
                    subprocess.run([tool, *args], check=True, timeout=3)
                    return True
                except (subprocess.SubprocessError, OSError) as e:
                    log.warning("%s failed: %s", tool, e)
        return False
    try:
        from pynput.keyboard import Controller, Key
        kb = Controller()
        # release modifiers the user may still hold from Ctrl+Alt+Space
        for k in (Key.alt, Key.alt_l, Key.alt_r, Key.alt_gr, Key.shift, Key.space):
            try:
                kb.release(k)
            except Exception:  # noqa: BLE001
                pass
        time.sleep(0.05)
        with kb.pressed(Key.ctrl):
            kb.press("v")
            kb.release("v")
        return True
    except Exception as e:  # noqa: BLE001
        log.warning("paste failed: %s", e)
        return False
