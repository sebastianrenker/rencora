"""actions/vault.py — Markdown memory vault (Rencora-native, inspired by
the concept of a file-based AI memory).

Exports Rencora's memories, knowledge, and open tasks into a portable,
human-readable Markdown folder under the home directory. Purely from the
already-existing Rencora data — no external content.

Actions: export | status.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from database.db import all_knowledge, list_todos


def _default_root() -> Path:
    docs = Path.home() / "Documents"
    base = docs if docs.exists() else Path.home()
    return base / "RENCORA Vault"


def _safe_root(path) -> Path:
    if not path:
        return _default_root()
    try:
        p = Path(str(path)).expanduser().resolve()
        home = Path.home().resolve()
        if p == home or home in p.parents:
            return p
    except Exception:
        pass
    return _default_root()


def _memory_md(mem, level: int = 0) -> str:
    lines: list[str] = []
    if isinstance(mem, dict):
        for k, v in mem.items():
            if isinstance(v, dict) and "value" in v and not isinstance(v["value"], (dict, list)):
                lines.append(f"- **{k}:** {v['value']}")
            elif isinstance(v, (dict, list)) and v:
                lines.append(f"\n{'#' * min(level + 2, 6)} {k}\n")
                lines.append(_memory_md(v, level + 1))
            elif not isinstance(v, (dict, list)):
                lines.append(f"- **{k}:** {v}")
    elif isinstance(mem, list):
        for item in mem:
            lines.append(f"- {item}")
    else:
        lines.append(str(mem))
    return "\n".join(lines)


def _write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


def _export(root: Path) -> dict:
    root.mkdir(parents=True, exist_ok=True)
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    # Memories
    try:
        from memory.memory_manager import load_memory
        mem = load_memory() or {}
    except Exception:
        mem = {}
    mem_md = _memory_md(mem).strip() or "_No memories yet._"
    _write(root / "memories.md", f"# Memories\n\n_As of: {now}_\n\n{mem_md}\n")

    # Knowledge
    know = all_knowledge()
    if know:
        parts = []
        for k in know:
            tags = (" · " + ", ".join(k["tags"])) if k.get("tags") else ""
            parts.append(f"- **#{k['id']}**{tags}\n  {k['summary']}")
        know_md = "\n".join(parts)
    else:
        know_md = "_No knowledge stored yet._"
    _write(root / "knowledge.md", f"# Knowledge\n\n_As of: {now}_\n\n{know_md}\n")

    # Tasks
    todos = list_todos(include_done=False)
    todo_md = ("\n".join(f"- [ ] #{t['id']} {t['title']} (prio {t['priority']})" for t in todos)
               if todos else "_No open tasks._")
    _write(root / "tasks.md", f"# Open tasks\n\n_As of: {now}_\n\n{todo_md}\n")

    # Index
    index = (
        f"# RENCORA Vault\n\n"
        f"Portable Markdown memory of Rencora (Renker Industries).\n\n"
        f"_Exported: {now}_\n\n"
        f"- [[memories]] — memories\n"
        f"- [[knowledge]] — knowledge ({len(know)})\n"
        f"- [[tasks]] — open tasks ({len(todos)})\n"
    )
    _write(root / "index.md", index)

    return {"root": root, "knowledge": len(know), "tasks": len(todos)}


def vault(parameters=None, player=None) -> str:
    p = parameters or {}
    action = str(p.get("action", "export")).strip().lower()
    root = _safe_root(p.get("path"))

    if action == "status":
        if root.exists():
            files = [f.name for f in root.glob("*.md")]
            return f"Vault at {root} ({len(files)} files: {', '.join(sorted(files))})."
        return f"No vault created yet (the default path would be {root})."

    if action == "export":
        try:
            r = _export(root)
        except Exception as e:
            return f"Vault export failed: {e}"
        return (f"Vault exported to {r['root']} — "
                f"{r['knowledge']} knowledge entry/entries, {r['tasks']} open task(s). "
                f"Readable and reusable as Markdown (e.g. in Obsidian).")

    return "Unknown action. Allowed: export, status."
