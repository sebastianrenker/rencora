"""Tests fuer den Git-Assistenten (nicht-destruktiv)."""

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from actions.git_tool import git_tool


def _init_repo(path: Path):
    def g(*a):
        subprocess.run(["git", *a], cwd=path, capture_output=True, text=True)
    g("init")
    g("config", "user.email", "t@example.com")
    g("config", "user.name", "Test")
    g("config", "commit.gpgsign", "false")
    return g


def test_status_log_commit_flow(tmp_path):
    g = _init_repo(tmp_path)
    (tmp_path / "a.txt").write_text("hallo", encoding="utf-8")
    cwd = str(tmp_path)

    assert "a.txt" in git_tool({"action": "status", "path": cwd})
    assert "Nichts gestaged" in git_tool({"action": "commit", "message": "x", "path": cwd})
    assert "Gestaged" in git_tool({"action": "stage", "file": "a.txt", "path": cwd})
    assert "Commit erstellt" in git_tool({"action": "commit", "message": "erster", "path": cwd})
    assert "erster" in git_tool({"action": "log", "path": cwd})


def test_commit_requires_message(tmp_path):
    _init_repo(tmp_path)
    out = git_tool({"action": "commit", "path": str(tmp_path)})
    assert "Commit-Nachricht" in out


def test_destructive_actions_are_not_executed():
    for act, cmd in (("reset", "reset"), ("clean", "clean"), ("force_push", "push")):
        out = git_tool({"action": act})
        assert "irreversibel" in out and "nicht automatisch" in out


def test_non_repo_reports(tmp_path):
    out = git_tool({"action": "status", "path": str(tmp_path)})
    assert "Kein Git-Repository" in out
