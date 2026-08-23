"""
actions/gesture_control.py — Rencora-Handsteuerung: den PC per Webcam-
Handgesten bedienen, ganz ohne Maus.

Gesten (eine Hand vor die Webcam):
  - Nur Zeigefinger              -> Cursor folgt dem Zeigefinger
  - Daumen + Zeigefinger (Pinch) -> Linksklick; zusammenhalten & bewegen = Ziehen
  - Daumen + Mittelfinger        -> Rechtsklick
  - Zeige- + Mittelfinger hoch   -> Scrollen (Hand hoch/runter bewegen)
  - Offene Hand (alle Finger)    -> Pause (Steuerung ruht)
  - Faust                        -> Ruhe / nichts

Nutzt mediapipe (Hand-Tracking) + pyautogui (Maus/Scroll). Laeuft als
Hintergrund-Thread; Start/Stopp per Sprachbefehl. Die Gestenerkennung
(`classify`) ist eine reine Funktion und unabhaengig von Webcam/mediapipe
testbar.
"""
from __future__ import annotations

import threading
import time

_state = {"running": False, "thread": None, "error": None, "gesture": None}

_PINCH = 0.05        # Schwelle Daumen-Fingerspitze (normalisiert)
_SMOOTHING = 0.35
_SCROLL_DEADZONE = 0.02
_RIGHT_COOLDOWN = 0.8

# mediapipe-Hand-Landmark-Indizes
_TIPS = (8, 12, 16, 20)   # Zeige-, Mittel-, Ring-, kleiner Finger (Spitzen)
_PIPS = (6, 10, 14, 18)   # zugehoerige mittlere Gelenke
_THUMB, _INDEX, _MIDDLE = 4, 8, 12


def _dist(a, b) -> float:
    return ((a.x - b.x) ** 2 + (a.y - b.y) ** 2) ** 0.5


def _fingers_up(lm) -> list[bool]:
    """Zeige-/Mittel-/Ring-/kleiner Finger gestreckt? (Spitze oberhalb Gelenk)."""
    return [lm[t].y < lm[p].y for t, p in zip(_TIPS, _PIPS)]


def classify(lm) -> str:
    """Ordnet 21 Hand-Landmarks einer Geste zu:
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
        _state["error"] = "Webcam konnte nicht geoeffnet werden."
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
                _state["gesture"] = "Klick/Ziehen"
            else:
                _release()
                if g == "right":
                    now = time.time()
                    if now - last_right > _RIGHT_COOLDOWN:
                        pyautogui.click(button="right", _pause=False)
                        last_right = now
                    scroll_anchor = None
                    _state["gesture"] = "Rechtsklick"
                elif g == "scroll":
                    if scroll_anchor is None:
                        scroll_anchor = idx.y
                    dy = idx.y - scroll_anchor
                    if abs(dy) > _SCROLL_DEADZONE:
                        pyautogui.scroll(int(-dy * 1200), _pause=False)
                        scroll_anchor = idx.y
                    _state["gesture"] = "Scrollen"
                elif g == "move":
                    px += (idx.x * sw - px) * _SMOOTHING
                    py += (idx.y * sh - py) * _SMOOTHING
                    pyautogui.moveTo(px, py, _pause=False)
                    scroll_anchor = None
                    _state["gesture"] = "Cursor"
                else:  # pause | idle
                    scroll_anchor = None
                    _state["gesture"] = "Pause" if g == "pause" else "Ruhe"

            time.sleep(0.01)
    finally:
        _release()
        cap.release()
        hands.close()


def gesture_control(parameters: dict, player=None) -> str:
    """Tool-Entry-Point. action: start | stop | status."""
    action = (parameters.get("action") or "start").lower()

    if action == "status":
        if _state["running"]:
            g = _state.get("gesture") or "bereit"
            return f"Handsteuerung ist aktiv (aktuell: {g})."
        if _state["error"]:
            return f"Handsteuerung inaktiv. Letzter Fehler: {_state['error']}"
        return "Handsteuerung ist inaktiv."

    if action == "stop":
        if not _state["running"]:
            return "Handsteuerung war bereits aus."
        _state["running"] = False
        t = _state["thread"]
        if t:
            t.join(timeout=2)
        _state["gesture"] = None
        return "Handsteuerung gestoppt."

    if _state["running"]:
        return "Handsteuerung laeuft bereits."
    try:
        import cv2          # noqa: F401
        import mediapipe    # noqa: F401
        import pyautogui    # noqa: F401
    except ImportError as e:
        return (f"Handsteuerung braucht ein fehlendes Paket: {e}. "
                "Installiere: pip install mediapipe opencv-python pyautogui")

    _state["error"] = None
    _state["running"] = True
    t = threading.Thread(target=_loop, daemon=True, name="GestureControl")
    _state["thread"] = t
    t.start()
    time.sleep(0.8)
    if _state["error"]:
        _state["running"] = False
        return f"Handsteuerung konnte nicht starten: {_state['error']}"
    return ("Handsteuerung aktiv! Zeigefinger = Cursor, Daumen+Zeigefinger = "
            "Klick/Ziehen, Daumen+Mittelfinger = Rechtsklick, Zeige- und "
            "Mittelfinger hoch = Scrollen, offene Hand = Pause. "
            "Sag 'stopp Handsteuerung' zum Beenden.")
