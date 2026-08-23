"""Tests fuer das proaktive Event-System und den Command-Produzenten."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from database import db
from actions.events import events
from core import proactive


def _fresh_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "e.db")
    monkeypatch.setattr(db, "_initialized", False)
    db.init_db()


def test_record_pending_dismiss(tmp_path, monkeypatch):
    _fresh_db(tmp_path, monkeypatch)
    eid = db.record_event("build.failed", {"label": "build", "code": 1})
    pend = db.pending_events()
    assert len(pend) == 1 and pend[0]["id"] == eid
    assert db.mark_event_handled(eid) is True
    assert db.pending_events() == []


def test_events_tool(tmp_path, monkeypatch):
    _fresh_db(tmp_path, monkeypatch)
    assert "Keine offenen" in events({"action": "list"})
    eid = db.record_event("test.failed", {"label": "pytest", "code": 2})
    listing = events({"action": "list"})
    assert "pytest" in listing and "Exit 2" in listing
    assert "abgehakt" in events({"action": "dismiss", "id": eid})
    assert "Keine offenen" in events({"action": "list"})


def test_check_command_records_on_failure(tmp_path, monkeypatch):
    _fresh_db(tmp_path, monkeypatch)
    res = proactive.check_command("failtest", [sys.executable, "-c", "import sys; sys.exit(3)"])
    assert res["ok"] is False and res["code"] == 3
    assert len(db.pending_events()) == 1


def test_check_command_silent_on_success(tmp_path, monkeypatch):
    _fresh_db(tmp_path, monkeypatch)
    res = proactive.check_command("oktest", [sys.executable, "-c", "pass"])
    assert res["ok"] is True
    assert db.pending_events() == []
