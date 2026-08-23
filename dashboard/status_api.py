"""dashboard/status_api.py — Datenschicht fuer die zentrale Status-Ansicht
(Teil 14). Reine, testbare Zusammenstellung; die HTTP-Endpunkte in server.py
sind duenne, auth-geschuetzte Wrapper darum.

Alles nur-lesend. Keine Secrets, keine privaten Inhalte.
"""

from __future__ import annotations

from database.db import list_todos, pending_events
from core import policy


def tasks_payload(limit: int = 50) -> dict:
    tasks = list_todos(include_done=False)[:limit]
    return {"count": len(tasks), "tasks": tasks}


def events_payload(limit: int = 20) -> dict:
    evs = pending_events(limit=limit)
    return {"count": len(evs), "events": evs}


def tools_payload() -> dict:
    reg = policy.registry()
    return {"count": len(reg), "tools": reg}


def status_payload() -> dict:
    """Kompakte Gesamtsicht fuer die zentrale Statusanzeige."""
    return {
        "online": True,
        "open_tasks": tasks_payload()["count"],
        "open_events": events_payload()["count"],
        "tools": tools_payload()["count"],
    }
