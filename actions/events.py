"""actions/events.py — fetch proactive events (part 8).

Inform-only: lists open events (e.g. failed builds/tests) and marks them
as handled on request. Does not execute anything itself.
"""

from __future__ import annotations

from database.db import pending_events, mark_event_handled


def _fmt(e: dict) -> str:
    payload = e.get("payload") or {}
    label = payload.get("label", "")
    code = payload.get("code")
    head = f"#{e['id']} {e['event_type']}"
    if label:
        head += f" — {label}"
    if code is not None:
        head += f" (Exit {code})"
    tail = payload.get("output_tail")
    if tail:
        last = tail.strip().splitlines()[-1] if tail.strip() else ""
        if last:
            head += f": {last[:160]}"
    return head


def events(parameters=None, player=None) -> str:
    p = parameters or {}
    action = str(p.get("action", "list")).strip().lower()

    if action == "dismiss":
        try:
            eid = int(p.get("id"))
        except (TypeError, ValueError):
            return "The event id is required to dismiss it."
        return (f"Event #{eid} dismissed." if mark_event_handled(eid)
                else f"No open event with id {eid}.")

    if action == "list":
        evs = pending_events()
        if not evs:
            return "No open events."
        return f"{len(evs)} open event(s):\n" + "\n".join(_fmt(e) for e in evs)

    return "Unknown action. Allowed: list, dismiss."
