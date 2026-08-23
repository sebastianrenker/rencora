"""Tests fuer die Status-Datenschicht der Dashboard-Ansicht (Teil 14)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from database import db
from dashboard import status_api


def _fresh(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "s.db")
    monkeypatch.setattr(db, "_initialized", False)
    db.init_db()


def test_tasks_and_events_payload(tmp_path, monkeypatch):
    _fresh(tmp_path, monkeypatch)
    db.create_todo("Etwas erledigen")
    db.record_event("build.failed", {"label": "build", "code": 1})
    assert status_api.tasks_payload()["count"] == 1
    assert status_api.events_payload()["count"] == 1
    assert status_api.tasks_payload()["tasks"][0]["title"] == "Etwas erledigen"


def test_tools_payload_is_full_registry():
    p = status_api.tools_payload()
    assert p["count"] >= 35
    assert all("permissions" in t and "risk" in t for t in p["tools"])


def test_status_payload_overview(tmp_path, monkeypatch):
    _fresh(tmp_path, monkeypatch)
    s = status_api.status_payload()
    assert s["online"] is True
    assert s["open_tasks"] == 0
    assert s["tools"] >= 35
