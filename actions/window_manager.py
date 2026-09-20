"""
actions/window_manager.py — window management by voice command (wish 1.3).

"Focus Chrome", "Minimize everything", "Maximize Spotify",
"Show Chrome and Word side by side", "Which windows are open?"

Basic version of the desired window management - deliberately without
"predictive" behavior (that needs usage data first), but immediately
usable and reliable. Uses pygetwindow (already in requirements.txt).
"""
from __future__ import annotations

import sys


def _windows():
    import pygetwindow as gw
    return [w for w in gw.getAllWindows() if w.title.strip() and w.visible]


def _find(title_part: str):
    needle = title_part.lower().strip()
    return [w for w in _windows() if needle in w.title.lower()]


def window_manager(parameters: dict, player=None) -> str:
    """Tool entry point. actions: list|focus|minimize|maximize|close|minimize_all|side_by_side."""
    if sys.platform != "win32":
        return "Window management is only available on Windows."

    action = (parameters.get("action") or "list").lower()
    title  = parameters.get("window_title") or ""
    title2 = parameters.get("second_window") or ""

    try:
        import pygetwindow as gw  # noqa: F401
    except ImportError:
        return "pygetwindow is missing. Install it with: pip install pygetwindow"

    if action == "list":
        wins = _windows()
        if not wins:
            return "No open windows found."
        titles = [w.title[:60] for w in wins[:15]]
        return f"{len(wins)} open windows: " + "; ".join(titles)

    if action == "minimize_all":
        count = 0
        for w in _windows():
            try:
                w.minimize(); count += 1
            except Exception:
                pass
        return f"{count} windows minimized - clean desktop."

    if action == "side_by_side":
        if not title or not title2:
            return "Please provide two window names (window_title and second_window)."
        a, b = _find(title), _find(title2)
        if not a or not b:
            missing = title if not a else title2
            return f"Window '{missing}' not found. Say 'which windows are open' for the list."
        try:
            import pyautogui
            sw, sh = pyautogui.size()
            for win, x in ((a[0], 0), (b[0], sw // 2)):
                win.restore()
                win.resizeTo(sw // 2, sh)
                win.moveTo(x, 0)
                win.activate()
            return f"'{a[0].title[:40]}' on the left, '{b[0].title[:40]}' on the right."
        except Exception as e:
            return f"Arranging failed: {e}"


    if not title:
        return "Please tell me which window you mean."
    hits = _find(title)
    if not hits:
        return f"No window with '{title}' in the title found. Say 'which windows are open'."
    w = hits[0]
    try:
        if action == "focus":
            w.restore(); w.activate()
            return f"'{w.title[:50]}' is now in the foreground."
        if action == "minimize":
            w.minimize()
            return f"'{w.title[:50]}' minimized."
        if action == "maximize":
            w.restore(); w.maximize()
            return f"'{w.title[:50]}' maximized."
        if action == "close":
            w.close()
            return f"'{w.title[:50]}' closed."
        return f"Unknown action '{action}'."
    except Exception as e:
        return f"Action failed: {e}"
