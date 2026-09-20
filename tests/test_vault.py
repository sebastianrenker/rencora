"""Tests for the Markdown memory vault export."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from database import db
import actions.vault as vault_mod
from actions.vault import vault


def _setup(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "v.db")
    monkeypatch.setattr(db, "_initialized", False)
    db.init_db()
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    import memory.memory_manager as mm
    monkeypatch.setattr(mm, "load_memory", lambda: {"preferences": {"style": {"value": "direct"}}})


def test_export_creates_markdown(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    db.create_todo("Test release", priority=2)
    db.insert_knowledge("manual", "", "Rencora uses DPAPI for secrets")

    out = vault({"action": "export"})
    assert "exported" in out

    root = tmp_path / "RENCORA Vault"
    for name in ("index.md", "memories.md", "knowledge.md", "tasks.md"):
        assert (root / name).exists(), name
    assert "DPAPI" in (root / "knowledge.md").read_text(encoding="utf-8")
    assert "Test release" in (root / "tasks.md").read_text(encoding="utf-8")
    assert "direct" in (root / "memories.md").read_text(encoding="utf-8")


def test_status_reports_path(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    assert "No vault" in vault({"action": "status"})
    vault({"action": "export"})
    assert "index.md" in vault({"action": "status"})


def test_path_outside_home_falls_back(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    # A path outside home must not be accepted -> default path
    root = vault_mod._safe_root("C:/Windows/Temp/evil")
    assert (tmp_path in root.parents) or (root == tmp_path / "RENCORA Vault")
