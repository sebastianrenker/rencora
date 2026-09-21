"""Central access to the Gemini key with DPAPI protection at rest.

On the first read, a key stored in plaintext is automatically encrypted
with DPAPI (`gemini_api_key_enc`) and the plaintext is removed from the
configuration. The encrypted blob is bound to the Windows user account.
On non-Windows systems the plaintext fallback remains.
"""

import base64
import json
import logging
import sys
from pathlib import Path

from core import dpapi

_PLAIN = "gemini_api_key"
_ENC = "gemini_api_key_enc"
_PLACEHOLDER = "PASTE_YOUR_GEMINI_API_KEY_HERE"
_cache: str | None = None
_log = logging.getLogger("rencora.secrets")


def _valid(key: str | None) -> bool:
    """True only for a real key (not empty, not the template
    placeholder). This way the setup window appears on a first install."""
    k = (key or "").strip()
    return bool(k) and k != _PLACEHOLDER


def _config_path() -> Path:
    base = Path(sys.executable).parent if getattr(sys, "frozen", False) \
        else Path(__file__).resolve().parent.parent
    return base / "config" / "api_keys.json"


def _load() -> dict:
    try:
        return json.loads(_config_path().read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save(d: dict) -> None:
    _config_path().write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def get_gemini_key() -> str:
    global _cache
    if _cache:
        return _cache
    d = _load()
    enc = d.get(_ENC)
    if enc and dpapi.available():
        try:
            val = dpapi.unprotect(base64.b64decode(enc)).decode("utf-8")
            if _valid(val):
                _cache = val
                return _cache
        except Exception:
            _log.warning(
                "DPAPI decryption of the Gemini key failed "
                "(corrupt blob or different Windows account). No key loaded."
            )
    plain = d.get(_PLAIN, "") or ""
    if not _valid(plain):
        return ""   # placeholder/empty -> no real key yet
    if dpapi.available():
        try:
            d[_ENC] = base64.b64encode(dpapi.protect(plain.encode("utf-8"))).decode("ascii")
            d.pop(_PLAIN, None)
            _save(d)
        except Exception:
            _log.warning(
                "DPAPI migration of the plaintext key failed; "
                "the key remains stored in plaintext for now."
            )
    _cache = plain
    return plain


def set_gemini_key(key: str, extra: dict | None = None) -> None:
    global _cache
    d = _load()
    if extra:
        d.update(extra)
    if dpapi.available():
        d[_ENC] = base64.b64encode(dpapi.protect(key.encode("utf-8"))).decode("ascii")
        d.pop(_PLAIN, None)
    else:
        d[_PLAIN] = key
    _save(d)
    _cache = key


def is_configured() -> bool:
    d = _load()
    enc = d.get(_ENC)
    if enc and dpapi.available():
        try:
            return _valid(dpapi.unprotect(base64.b64decode(enc)).decode("utf-8"))
        except Exception:
            pass
    return _valid(d.get(_PLAIN, "") or "")
