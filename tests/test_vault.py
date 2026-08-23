"""Tests fuer den Markdown-Gedaechtnis-Vault-Export."""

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
    monkeypatch.setattr(mm, "load_memory", lambda: {"preferences": {"stil": {"value": "direkt"}}})


def test_export_creates_markdown(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    db.create_todo("Release testen", priority=2)
    db.insert_knowledge("manual", "", "Rencora nutzt DPAPI fuer Secrets")

    out = vault({"action": "export"})
    assert "exportiert" in out

    root = tmp_path / "RENCORA Vault"
    for name in ("index.md", "memories.md", "knowledge.md", "tasks.md"):
        assert (root / name).exists(), name
    assert "DPAPI" in (root / "knowledge.md").read_text(encoding="utf-8")
    assert "Release testen" in (root / "tasks.md").read_text(encoding="utf-8")
    assert "direkt" in (root / "memories.md").read_text(encoding="utf-8")


def test_status_reports_path(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    assert "Noch kein Vault" in vault({"action": "status"})
    vault({"action": "export"})
    assert "index.md" in vault({"action": "status"})


def test_path_outside_home_falls_back(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    # Ein Pfad ausserhalb des Home darf nicht akzeptiert werden -> Standardpfad
    root = vault_mod._safe_root("C:/Windows/Temp/evil")
    assert (tmp_path in root.parents) or (root == tmp_path / "RENCORA Vault")
