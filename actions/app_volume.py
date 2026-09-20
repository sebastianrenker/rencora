"""
actions/app_volume.py — per-application volume mixer (Windows).

Wish 1.1: "Fine-tuning of the volume mixer at the application level."
Uses pycaw (already in requirements.txt) to set/read/mute the volume of
individual programs - like the Windows volume mixer, but by voice command:
"Set Spotify to 30 percent", "Mute Chrome",
"Which apps are currently playing sound?".
"""
from __future__ import annotations

import sys


def _sessions():
    from pycaw.pycaw import AudioUtilities
    return [s for s in AudioUtilities.GetAllSessions() if s.Process]


def _match(sessions, app_name: str):
    needle = app_name.lower().replace(".exe", "").strip()
    hits = []
    for s in sessions:
        pname = (s.Process.name() or "").lower().replace(".exe", "")
        if needle == pname or needle in pname or pname in needle:
            hits.append(s)
    return hits


def app_volume(parameters: dict, player=None) -> str:
    """Tool entry point. actions: list | set | mute | unmute."""
    if sys.platform != "win32":
        return "App volume control is only available on Windows."

    action = (parameters.get("action") or "list").lower()
    app    = parameters.get("app_name") or ""
    level  = parameters.get("level")

    try:
        sessions = _sessions()
    except Exception as e:
        return f"Could not read audio sessions: {e}"

    if action == "list":
        if not sessions:
            return "No application is currently playing sound."
        lines = []
        for s in sessions:
            try:
                vol = s.SimpleAudioVolume
                pct = round(vol.GetMasterVolume() * 100)
                muted = " (muted)" if vol.GetMute() else ""
                lines.append(f"{s.Process.name()}: {pct}%{muted}")
            except Exception:
                continue
        return "Active audio applications: " + "; ".join(lines)

    if not app:
        return "Please tell me which application you mean (e.g. Spotify, Chrome)."

    hits = _match(sessions, app)
    if not hits:
        names = ", ".join(sorted({s.Process.name() for s in sessions})) or "none"
        return (f"'{app}' is not playing sound right now or is not running. "
                f"Active audio apps: {names}.")

    changed = []
    for s in hits:
        try:
            vol = s.SimpleAudioVolume
            if action == "set":
                if level is None:
                    return "Please specify a target volume in percent (0-100)."
                pct = max(0.0, min(100.0, float(level)))
                vol.SetMasterVolume(pct / 100.0, None)
                changed.append(f"{s.Process.name()} to {round(pct)}%")
            elif action == "mute":
                vol.SetMute(1, None)
                changed.append(f"{s.Process.name()} muted")
            elif action == "unmute":
                vol.SetMute(0, None)
                changed.append(f"{s.Process.name()} unmuted")
            else:
                return f"Unknown action '{action}'. Allowed: list, set, mute, unmute."
        except Exception as e:
            changed.append(f"{s.Process.name()}: error ({e})")

    return "Done: " + "; ".join(changed)
