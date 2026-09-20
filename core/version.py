"""
core/version.py — central version number + update check.

The update source is deliberately configurable (config/api_keys.json, key
"update_url"): as soon as Renker Industries hosts releases somewhere (own
server, GitHub Releases, ...), the URL points at a JSON of the form

    { "version": "21.1", "download_url": "https://.../Rencora_Setup_v21.1.exe",
      "notes": "What's new ..." }

Without a configured URL, check_for_update() cleanly reports "no source" —
nothing is faked.
"""
import json
import sys
from pathlib import Path

VERSION = "21.7"


def _base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


def _update_url() -> str | None:
    try:
        cfg = json.loads((_base_dir() / "config" / "api_keys.json")
                         .read_text(encoding="utf-8"))
        url = cfg.get("update_url", "").strip()
        return url or None
    except Exception:
        return None


def _newer(remote: str, local: str) -> bool:
    """Numeric version comparison ('21.10' > '21.9', unlike strings)."""
    def parts(v):
        return [int(p) for p in v.split(".") if p.isdigit()]
    return parts(remote) > parts(local)


def check_for_update(timeout: int = 8) -> dict:
    """
    Result dict:
      {"status": "no_source"}                          — no update_url set
      {"status": "error", "detail": "..."}             — network/format error
      {"status": "up_to_date", "version": VERSION}
      {"status": "update", "version": "...", "download_url": "...", "notes": "..."}
    """
    url = _update_url()
    if not url:
        return {"status": "no_source"}
    try:
        import requests
        data = requests.get(url, timeout=timeout).json()
        remote = str(data.get("version", "")).strip()
        if not remote:
            return {"status": "error", "detail": "manifest without a 'version' field"}
        if _newer(remote, VERSION):
            return {
                "status": "update",
                "version": remote,
                "download_url": data.get("download_url", ""),
                "notes": data.get("notes", ""),
            }
        return {"status": "up_to_date", "version": VERSION}
    except Exception as e:
        return {"status": "error", "detail": str(e)}
