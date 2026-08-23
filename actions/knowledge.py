"""actions/knowledge.py — semantisches Gedaechtnis (Teil 6): durchsuchbare
Wissensbasis mit Vektor-Einbettungen ueber die knowledge-Tabelle.

Aktionen: add (Wissen ablegen) | search (semantisch abrufen).
"""

from __future__ import annotations

from database.db import insert_knowledge, search_knowledge


def knowledge(parameters=None, player=None) -> str:
    p = parameters or {}
    action = str(p.get("action", "search")).strip().lower()

    if action == "add":
        text = (p.get("text") or "").strip()
        if not text:
            return "Zum Speichern fehlt der Text."
        tags = p.get("tags")
        if isinstance(tags, str):
            tags = [t.strip() for t in tags.split(",") if t.strip()]
        kid = insert_knowledge("manual", str(p.get("source") or ""), text, tags)
        return f"Wissen #{kid} gespeichert."

    if action == "search":
        query = (p.get("query") or "").strip()
        if not query:
            return "Wonach soll ich im Wissensspeicher suchen?"
        try:
            top_k = int(p.get("top_k") or 5)
        except (TypeError, ValueError):
            top_k = 5
        hits = search_knowledge(query, top_k=top_k)
        if not hits:
            return "Nichts Passendes im Wissensspeicher gefunden."
        lines = [f"#{h['id']} (Score {h['score']}) {h['summary'][:180]}" for h in hits]
        return "Treffer aus dem Wissensspeicher:\n" + "\n".join(lines)

    return "Unbekannte Aktion. Erlaubt: add, search."
