"""actions/knowledge.py — semantic memory (part 6): a searchable
knowledge base with vector embeddings over the knowledge table.

Actions: add (store knowledge) | search (retrieve semantically).
"""

from __future__ import annotations

from database.db import insert_knowledge, search_knowledge


def knowledge(parameters=None, player=None) -> str:
    p = parameters or {}
    action = str(p.get("action", "search")).strip().lower()

    if action == "add":
        text = (p.get("text") or "").strip()
        if not text:
            return "The text to store is missing."
        tags = p.get("tags")
        if isinstance(tags, str):
            tags = [t.strip() for t in tags.split(",") if t.strip()]
        kid = insert_knowledge("manual", str(p.get("source") or ""), text, tags)
        return f"Knowledge #{kid} stored."

    if action == "search":
        query = (p.get("query") or "").strip()
        if not query:
            return "What should I search for in the knowledge store?"
        try:
            top_k = int(p.get("top_k") or 5)
        except (TypeError, ValueError):
            top_k = 5
        hits = search_knowledge(query, top_k=top_k)
        if not hits:
            return "Nothing suitable found in the knowledge store."
        lines = [f"#{h['id']} (score {h['score']}) {h['summary'][:180]}" for h in hits]
        return "Hits from the knowledge store:\n" + "\n".join(lines)

    return "Unknown action. Allowed: add, search."
