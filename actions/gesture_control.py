"""
actions/gesture_control.py — Rencora hand control: operate the PC via
webcam hand gestures, completely without a mouse.

Gestures (one hand in front of the webcam):
  - Index finger only            -> cursor follows the index finger
  - Thumb + index finger (pinch) -> left click; hold together & move = drag
  - Thumb + middle finger        -> right click
  - Index + middle finger up     -> scroll (move hand up/down)
  - Open hand (all fingers)      -> pause (control idles)
  - Fist                         -> idle / nothing

Uses mediapipe (hand tracking) + pyautogui (mouse/scroll). Runs as a
background thread; start/stop by voice command. The gesture recognition
(`classify`) is a pure function and testable independently of
webcam/mediapipe.
"""
from __future__ import annotations

import threading
import time

_state = {"running": False, "thread": None, "error": None, "gesture": None}

_PINCH = 0.05        # threshold thumb-fingertip (normalized)
_SMOOTHING = 0.35
_SCROLL_DEADZONE = 0.02
_RIGHT_COOLDOWN = 0.8

# mediapipe hand landmark indices
_TIPS = (8, 12, 16, 20)   # index, middle, ring, little finger (tips)
_PIPS = (6, 10, 14, 18)   # corresponding middle joints
_THUMB, _INDEX, _MIDDLE = 4, 8, 12


def _dist(a, b) -> float:
    return ((a.x - b.x) ** 2 + (a.y - b.y) ** 2) ** 0.5


def _fingers_up(lm) -> list[bool]:
    """Index/middle/ring/little finger extended? (tip above joint)."""
    return [lm[t].y < lm[p].y for t, p in zip(_TIPS, _PIPS)]


def classify(lm) -> str:
    """Maps 21 hand landmarks to a gesture:
    left | right | scroll | move | pause | idle."""
    up = _fingers_up(lm)
    if _dist(lm[_THUMB], lm[_INDEX]) < _PINCH:
        return "left"
    if _dist(lm[_THUMB], lm[_MIDDLE]) < _PINCH:
        return "right"
    if all(up):
        return "pause"
    if not any(up):
        return "idle"
    if up[0] and up[1] and not up[2] and not up[3]:
        return "scroll"
    return "move"


def _loop():
    import cv2
    import mediapipe as mp
    import pyautogui

    pyautogui.FAILSAFE = False
    sw, sh = pyautogui.size()
    hands = mp.solutions.hands.Hands(
        max_num_hands=1, model_complexity=0,
        min_detection_confidence=0.6, min_tracking_confidence=0.5,
    )
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        _state["error"] = "Could not open the webcam."
        _state["running"] = False
        return

    px, py = pyautogui.position()
    left_down = False
    last_right = 0.0
    scroll_anchor = None

    def _release():
        nonlocal left_down
        if left_down:
            try:
                pyautogui.mouseUp(_pause=False)
            except Exception:
                pass
            left_down = False

    try:
        while _state["running"]:
            ok, frame = cap.read()
            if not ok:
                time.sleep(0.05)
                continue
            frame = cv2.flip(frame, 1)
            res = hands.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            if not res.multi_hand_landmarks:
                _release()
                scroll_anchor = None
                _state["gesture"] = None
                time.sleep(0.01)
                continue

            lm = res.multi_hand_landmarks[0].landmark
            g = classify(lm)
            idx = lm[_INDEX]

            if g == "left":
                if not left_down:
                    pyautogui.mouseDown(_pause=False)
                    left_down = True
                px += (idx.x * sw - px) * _SMOOTHING
                py += (idx.y * sh - py) * _SMOOTHING
                pyautogui.moveTo(px, py, _pause=False)
                scroll_anchor = None
                _state["gesture"] = "Click/Drag"
            else:
                _release()
                if g == "right":
                    now = time.time()
                    if now - last_right > _RIGHT_COOLDOWN:
                        pyautogui.click(button="right", _pause=False)
                        last_right = now
                    scroll_anchor = None
                    _state["gesture"] = "Right click"
                elif g == "scroll":
                    if scroll_anchor is None:
                        scroll_anchor = idx.y
                    dy = idx.y - scroll_anchor
                    if abs(dy) > _SCROLL_DEADZONE:
                        pyautogui.scroll(int(-dy * 1200), _pause=False)
                        scroll_anchor = idx.y
                    _state["gesture"] = "Scroll"
                elif g == "move":
                    px += (idx.x * sw - px) * _SMOOTHING
                    py += (idx.y * sh - py) * _SMOOTHING
                    pyautogui.moveTo(px, py, _pause=False)
                    scroll_anchor = None
                    _state["gesture"] = "Cursor"
                else:  # pause | idle
                    scroll_anchor = None
                    _state["gesture"] = "Pause" if g == "pause" else "Idle"

            time.sleep(0.01)
    finally:
        _release()
        cap.release()
        hands.close()


def gesture_control(parameters: dict, player=None) -> str:
    """Tool entry point. action: start | stop | status."""
    action = (parameters.get("action") or "start").lower()

    if action == "status":
        if _state["running"]:
            g = _state.get("gesture") or "ready"
            return f"Hand control is active (currently: {g})."
        if _state["error"]:
            return f"Hand control inactive. Last error: {_state['error']}"
        return "Hand control is inactive."

    if action == "stop":
        if not _state["running"]:
            return "Hand control was already off."
        _state["running"] = False
        t = _state["thread"]
        if t:
            t.join(timeout=2)
        _state["gesture"] = None
        return "Hand control stopped."

    if _state["running"]:
        return "Hand control is already running."
    try:
        import cv2          # noqa: F401
        import mediapipe    # noqa: F401
        import pyautogui    # noqa: F401
    except ImportError as e:
        return (f"Hand control needs a missing package: {e}. "
                "Install: pip install mediapipe opencv-python pyautogui")

    _state["error"] = None
    _state["running"] = True
    t = threading.Thread(target=_loop, daemon=True, name="GestureControl")
    _state["thread"] = t
    t.start()
    time.sleep(0.8)
    if _state["error"]:
        _state["running"] = False
        return f"Hand control could not start: {_state['error']}"
    return ("Hand control active! Index finger = cursor, thumb+index = "
            "click/drag, thumb+middle = right click, index and "
            "middle finger up = scroll, open hand = pause. "
            "Say 'stop hand control' to end it.")
