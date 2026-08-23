"""Tests: Platzhalter/leerer Gemini-Key gilt als NICHT konfiguriert, damit das
Setup-Fenster bei Erstinstallation erscheint."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import secrets


def _use_config(tmp_path, monkeypatch, data: dict):
    p = tmp_path / "api_keys.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(secrets, "_config_path", lambda: p)
    monkeypatch.setattr(secrets, "_cache", None)
    return p


def test_placeholder_is_not_configured(tmp_path, monkeypatch):
    _use_config(tmp_path, monkeypatch, {"gemini_api_key": secrets._PLACEHOLDER, "os_system": "windows"})
    assert secrets.is_configured() is False
    assert secrets.get_gemini_key() == ""


def test_empty_is_not_configured(tmp_path, monkeypatch):
    _use_config(tmp_path, monkeypatch, {"gemini_api_key": "", "os_system": "windows"})
    assert secrets.is_configured() is False


def test_real_key_is_configured(tmp_path, monkeypatch):
    _use_config(tmp_path, monkeypatch, {"gemini_api_key": "AIzaSyRealExampleKey123", "os_system": "windows"})
    assert secrets.is_configured() is True
    assert secrets.get_gemini_key() == "AIzaSyRealExampleKey123"


def test_valid_helper():
    assert secrets._valid(secrets._PLACEHOLDER) is False
    assert secrets._valid("") is False
    assert secrets._valid("   ") is False
    assert secrets._valid("AIzaReal") is True
