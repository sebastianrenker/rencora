"""actions/git_tool.py — Git-Assistent (Teil 4). Sichere, nicht-destruktive
Git-Operationen ueber die CLI: status, log, diff, branch, stage, commit,
undo_last_commit (soft).

Bewusst NICHT automatisiert: irreversible/entfernte Operationen (reset --hard,
clean, checkout-discard, push, push --force). Danach gefragt, gibt das Tool den
exakten manuellen Befehl zurueck, statt ihn selbst auszufuehren.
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
        return 127, "git ist nicht installiert oder nicht im PATH."
    except subprocess.TimeoutExpired:
        return 124, "git-Aufruf hat das Zeitlimit ueberschritten."


def _is_repo(cwd: str) -> bool:
    code, _ = _git(["rev-parse", "--is-inside-work-tree"], cwd)
    return code == 0


def git_tool(parameters=None, player=None) -> str:
    p = parameters or {}
    action = str(p.get("action", "status")).strip().lower()
    cwd = str(p.get("path") or Path.cwd())

    if action in _DESTRUCTIVE:
        return ("Diese Operation ist irreversibel und wird nicht automatisch "
                f"ausgefuehrt. Bitte bei Bedarf selbst ausfuehren: {_DESTRUCTIVE[action]}")

    if not _is_repo(cwd):
        return f"Kein Git-Repository unter {cwd}."

    if action == "status":
        _, out = _git(["status", "--short", "--branch"], cwd)
        return out or "Arbeitsbaum sauber."

    if action == "log":
        n = str(p.get("count") or 10)
        _, out = _git(["log", f"-{n}", "--oneline", "--decorate"], cwd)
        return out or "Keine Commits."

    if action == "diff":
        args = ["diff", "--stat"]
        if p.get("staged"):
            args.insert(1, "--staged")
        if p.get("file"):
            args.append(str(p["file"]))
        _, out = _git(args, cwd)
        return out or "Keine Aenderungen."

    if action == "branch":
        _, out = _git(["branch", "--show-current"], cwd)
        return f"Aktueller Branch: {out}" if out else "Kein Branch (detached HEAD)."

    if action == "stage":
        target = str(p.get("file") or ".")
        code, out = _git(["add", target], cwd)
        if code != 0:
            return f"Stagen fehlgeschlagen: {out}"
        _, staged = _git(["diff", "--staged", "--stat"], cwd)
        return f"Gestaged: {target}\n{staged}".strip()

    if action == "commit":
        msg = (p.get("message") or "").strip()
        if not msg:
            return "Zum Commit fehlt eine Commit-Nachricht (message)."
        _, staged = _git(["diff", "--staged", "--name-only"], cwd)
        if not staged:
            return "Nichts gestaged. Erst mit action=stage vorbereiten."
        code, out = _git(["commit", "-m", msg], cwd)
        return ("Commit erstellt.\n" + out) if code == 0 else f"Commit fehlgeschlagen: {out}"

    if action == "undo_last_commit":
        # Nur soft: Aenderungen bleiben im Arbeitsbaum erhalten (reversibel).
        code, out = _git(["reset", "--soft", "HEAD~1"], cwd)
        return ("Letzter Commit rueckgaengig gemacht (Aenderungen bleiben "
                "erhalten.)" if code == 0 else f"Nicht moeglich: {out}")

    return ("Unbekannte Aktion. Erlaubt: status, log, diff, branch, stage, "
            "commit, undo_last_commit.")
