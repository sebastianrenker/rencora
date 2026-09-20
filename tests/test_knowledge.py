"""Tests for the semantic memory (knowledge add/search)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from database import db
from actions.knowledge import knowledge


def _fresh_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "k.db")
    monkeypatch.setattr(db, "_initialized", False)
    db.init_db()


def test_insert_stores_embedding(tmp_path, monkeypatch):
    _fresh_db(tmp_path, monkeypatch)
    kid = db.insert_knowledge("manual", "", "Rencora uses DPAPI for secrets")
    with db.get_connection() as conn:
        row = conn.execute("SELECT embedding FROM knowledge WHERE id=?", (kid,)).fetchone()
    assert row["embedding"] is not None


def test_search_ranks_relevant_first(tmp_path, monkeypatch):
    _fresh_db(tmp_path, monkeypatch)
    db.insert_knowledge("manual", "", "The dashboard uses AES-256-GCM encryption")
    db.insert_knowledge("manual", "", "Favorite cake is strawberry cake with cream")
    hits = db.search_knowledge("encryption in the dashboard", top_k=2)
    assert hits
    assert "AES" in hits[0]["summary"]


def test_action_layer(tmp_path, monkeypatch):
    _fresh_db(tmp_path, monkeypatch)
    assert "stored" in knowledge({"action": "add", "text": "The build runs on GitHub Actions"})
    out = knowledge({"action": "search", "query": "where does the build run"})
    assert "GitHub" in out
    assert "missing" in knowledge({"action": "add"})           # without text
    assert knowledge({"action": "xyz"}).startswith("Unknown")
