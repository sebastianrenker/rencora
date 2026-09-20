"""actions/git_tool.py — Git assistant (part 4). Safe, non-destructive
Git operations via the CLI: status, log, diff, branch, stage, commit,
undo_last_commit (soft).

Deliberately NOT automated: irreversible/remote operations (reset --hard,
clean, checkout-discard, push, push --force). When asked for those, the tool
returns the exact manual command instead of running it itself.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

_TIMEOUT = 20
_DESTRUCTIVE = {
    "reset": "git reset --hard",
    "clean": "git clean -fd",
    "push": "git push",
    "force_push": "git push --force",
    "discard": "git checkout --",
}


def _git(args: list[str], cwd: str) -> tuple[int, str]:
    try:
        r = subprocess.run(
            ["git", *args], cwd=cwd, capture_output=True, text=True,
            timeout=_TIMEOUT,
        )
        out = (r.stdout or "") + (("\n" + r.stderr) if r.stderr else "")
        return r.returncode, out.strip()
    except FileNotFoundError:
        return 127, "git is not installed or not in PATH."
    except subprocess.TimeoutExpired:
        return 124, "the git call exceeded the time limit."


def _is_repo(cwd: str) -> bool:
    code, _ = _git(["rev-parse", "--is-inside-work-tree"], cwd)
    return code == 0


def git_tool(parameters=None, player=None) -> str:
    p = parameters or {}
    action = str(p.get("action", "status")).strip().lower()
    cwd = str(p.get("path") or Path.cwd())

    if action in _DESTRUCTIVE:
        return ("This operation is irreversible and is not run automatically. "
                f"Please run it yourself if needed: {_DESTRUCTIVE[action]}")

    if not _is_repo(cwd):
        return f"No Git repository at {cwd}."

    if action == "status":
        _, out = _git(["status", "--short", "--branch"], cwd)
        return out or "Working tree clean."

    if action == "log":
        n = str(p.get("count") or 10)
        _, out = _git(["log", f"-{n}", "--oneline", "--decorate"], cwd)
        return out or "No commits."

    if action == "diff":
        args = ["diff", "--stat"]
        if p.get("staged"):
            args.insert(1, "--staged")
        if p.get("file"):
            args.append(str(p["file"]))
        _, out = _git(args, cwd)
        return out or "No changes."

    if action == "branch":
        _, out = _git(["branch", "--show-current"], cwd)
        return f"Current branch: {out}" if out else "No branch (detached HEAD)."

    if action == "stage":
        target = str(p.get("file") or ".")
        code, out = _git(["add", target], cwd)
        if code != 0:
            return f"Staging failed: {out}"
        _, staged = _git(["diff", "--staged", "--stat"], cwd)
        return f"Staged: {target}\n{staged}".strip()

    if action == "commit":
        msg = (p.get("message") or "").strip()
        if not msg:
            return "A commit message is missing for the commit (message)."
        _, staged = _git(["diff", "--staged", "--name-only"], cwd)
        if not staged:
            return "Nothing staged. Prepare it first with action=stage."
        code, out = _git(["commit", "-m", msg], cwd)
        return ("Commit created.\n" + out) if code == 0 else f"Commit failed: {out}"

    if action == "undo_last_commit":
        # Soft only: changes stay in the working tree (reversible).
        code, out = _git(["reset", "--soft", "HEAD~1"], cwd)
        return ("Last commit undone (changes are kept)."
                if code == 0 else f"Not possible: {out}")

    return ("Unknown action. Allowed: status, log, diff, branch, stage, "
            "commit, undo_last_commit.")
