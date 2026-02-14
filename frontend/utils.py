"""
Shared UI helpers used by all frontend windows.
"""

import ctypes
import os
import platform


def force_focus(window) -> None:
    """Force a tkinter/CTk window to the foreground on Windows and macOS."""
    try:
        system = platform.system()

        if system == "Darwin":  # macOS
            import subprocess
            subprocess.run([
                "osascript", "-e",
                f'tell application "System Events" to set frontmost of the first process whose unix id is {os.getpid()} to true'
            ], check=False, capture_output=True)
            window.lift()
            window.attributes("-topmost", True)
            window.update()
            window.after(200, lambda: window.attributes("-topmost", False))

        elif system == "Windows":
            hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
            ctypes.windll.user32.keybd_event(0x12, 0, 0, 0)
            ctypes.windll.user32.keybd_event(0x12, 0, 2, 0)
            ctypes.windll.user32.SetForegroundWindow(hwnd)

        else:  # Linux or other
            window.lift()
            window.attributes("-topmost", True)
            window.update()
            window.after(200, lambda: window.attributes("-topmost", False))

    except Exception:
        # Fallback for any platform
        window.lift()
        window.focus_force()
