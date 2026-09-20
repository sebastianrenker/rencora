"""
actions/smart_search.py — deep, content-based file search (wish 2.1).

"Find the file that's about the 2024 tax return"
"Find my notes on the BASI project"

Searches Documents/Desktop/Downloads recursively - not just file names,
but also the CONTENT of text files (txt, md, py, json, csv, log,
docx). Ranks hits by: file-name hit > content hit,
multiple search words > one, newer files > older.

Safety limits: max. 4000 files, max. 2 MB per file, max. 20
seconds - so the search never freezes the system.
"""
from __future__ import annotations

import time
from pathlib import Path

_TEXT_EXT = {".txt", ".md", ".py", ".json", ".csv", ".log", ".ini", ".bat", ".ps1", ".html", ".js"}
_MAX_FILES = 4000
_MAX_BYTES = 2 * 1024 * 1024
_MAX_SECONDS = 20.0
_SKIP_DIRS = {"node_modules", "__pycache__", ".git", "venv", ".venv",
              "AppData", "site-packages", "dist", "build"}


def _default_roots() -> list[Path]:
    home = Path.home()
    roots = []
    # "Dokumente" kept for German Windows installs (localized folder name).
    for name in ("Documents", "Dokumente", "Desktop", "Downloads"):
        p = home / name
        if p.is_dir():
            roots.append(p)
    return roots or [home]


def _read_text(path: Path) -> str:
    try:
        if path.suffix.lower() == ".docx":
            try:
                import docx
                d = docx.Document(str(path))
                return "\n".join(p.text for p in d.paragraphs)
            except Exception:
                return ""
        if path.stat().st_size > _MAX_BYTES:
            return ""
        return path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return ""


def _score(path: Path, words: list[str], now: float) -> tuple[float, str]:
    """Returns (score, hit kind). 0 = no hit."""
    name = path.name.lower()
    name_hits = sum(1 for w in words if w in name)
    content_hits = 0
    snippet_kind = ""

    if name_hits:
        snippet_kind = "filename"
    if path.suffix.lower() in _TEXT_EXT or path.suffix.lower() == ".docx":
        text = _read_text(path).lower()
        if text:
            content_hits = sum(1 for w in words if w in text)
            if content_hits and not snippet_kind:
                snippet_kind = "content"

    if not name_hits and not content_hits:
        return 0.0, ""

    score = name_hits * 10.0 + content_hits * 3.0

    if name_hits + content_hits >= len(words):
        score += 8.0

    try:
        age_days = (now - path.stat().st_mtime) / 86400
        if age_days < 30:
            score += max(0.0, 5.0 - age_days / 6)
    except Exception:
        pass
    return score, snippet_kind


def smart_search(parameters: dict, player=None) -> str:
    """Tool entry point. query (required), folder (optional)."""
    query = (parameters.get("query") or "").strip()
    if not query:
        return "Please tell me what to search for."
    words = [w.lower() for w in query.split() if len(w) >= 3][:8]
    if not words:
        words = [query.lower()]

    folder = parameters.get("folder")
    roots = [Path(folder)] if folder and Path(folder).is_dir() else _default_roots()

    started = time.time()
    scanned = 0
    results: list[tuple[float, Path, str]] = []

    for root in roots:
        try:
            iterator = root.rglob("*")
        except Exception:
            continue
        for path in iterator:
            if scanned >= _MAX_FILES or (time.time() - started) > _MAX_SECONDS:
                break
            try:
                if path.is_dir():
                    continue
                if any(part in _SKIP_DIRS for part in path.parts):
                    continue
                scanned += 1
                s, kind = _score(path, words, started)
                if s > 0:
                    results.append((s, path, kind))
            except Exception:
                continue

    if not results:
        return (f"Nothing found for '{query}' ({scanned} files searched in "
                f"{', '.join(str(r) for r in roots)}).")

    results.sort(key=lambda t: -t[0])
    top = results[:8]
    lines = [f"{p.name} ({kind} hit) - {p}" for _, p, kind in top]
    more = f" (+{len(results)-8} more)" if len(results) > 8 else ""
    return (f"{len(results)} hits for '{query}'{more}, best first: "
            + " | ".join(lines))
