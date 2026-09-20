"""
actions/adaptive_brightness.py — adaptive brightness via webcam (wish 1.2).

Measures the ambient brightness via the webcam every 10 seconds (mean
image brightness) and adjusts the screen brightness smoothly: dark room
-> screen darker (easier on the eyes), bright room -> brighter.

Honest note: setting the brightness works reliably on laptops/internal
displays (WMI). Many external desktop monitors cannot be controlled by
software on Windows - in that case the tool reports this cleanly instead
of pretending.
"""
from __future__ import annotations

import subprocess
import sys
import threading
import time

_state = {"running": False, "thread": None, "error": None, "last": None}

_MIN_BRIGHT, _MAX_BRIGHT = 25, 100
_INTERVAL = 10.0
_STEP_LIMIT = 15


def _ambient_to_target(mean_pixel: float) -> int:
    """Mean webcam brightness (0-255) -> target screen brightness (%)."""
    ratio = max(0.0, min(1.0, mean_pixel / 180.0))
    return int(_MIN_BRIGHT + ratio * (_MAX_BRIGHT - _MIN_BRIGHT))


def _set_brightness(percent: int) -> bool:
    """Sets brightness via WMI (laptops/internal displays)."""
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             f"(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods)"
             f".WmiSetBrightness(1,{percent})"],
            capture_output=True, timeout=5,
        )
        return r.returncode == 0
    except Exception:
        return False


def _loop():
    import cv2
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        _state["error"] = "Webcam not available."
        _state["running"] = False
        return
    current = None
    try:
        while _state["running"]:
            ok, frame = cap.read()
            if ok:
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                target = _ambient_to_target(float(gray.mean()))
                if current is None:
                    current = target
                else:

                    delta = max(-_STEP_LIMIT, min(_STEP_LIMIT, target - current))
                    current += delta
                if not _set_brightness(int(current)):
                    _state["error"] = ("The display cannot be controlled by software "
                                       "(typical for external desktop monitors).")
                    _state["running"] = False
                    return
                _state["last"] = int(current)

            for _ in range(int(_INTERVAL * 4)):
                if not _state["running"]:
                    break
                time.sleep(0.25)
    finally:
        cap.release()


def adaptive_brightness(parameters: dict, player=None) -> str:
    """Tool entry point. action: start | stop | status."""
    if sys.platform != "win32":
        return "Adaptive brightness is only available on Windows."
    action = (parameters.get("action") or "start").lower()

    if action == "status":
        if _state["running"]:
            return f"Adaptive brightness active (currently {_state['last']}%)."
        if _state["error"]:
            return f"Inactive. Last error: {_state['error']}"
        return "Adaptive brightness is inactive."

    if action == "stop":
        if not _state["running"]:
            return "Adaptive brightness was already off."
        _state["running"] = False
        t = _state["thread"]
        if t:
            t.join(timeout=3)
        return "Adaptive brightness stopped."

    if _state["running"]:
        return "Adaptive brightness is already running."
    try:
        import cv2  # noqa: F401
    except ImportError:
        return "opencv-python is missing. Install it with: pip install opencv-python"

    _state["error"] = None
    _state["running"] = True
    t = threading.Thread(target=_loop, daemon=True, name="AdaptiveBrightness")
    _state["thread"] = t
    t.start()
    time.sleep(1.2)
    if _state["error"]:
        _state["running"] = False
        return f"Could not start: {_state['error']}"
    return ("Adaptive brightness active - the screen now adjusts smoothly to the "
            "ambient light every 10 seconds. "
            "Say 'stop adaptive brightness' to end it.")
