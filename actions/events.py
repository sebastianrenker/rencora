"""actions/events.py — proaktive Ereignisse abrufen (Teil 8).

Nur-Informieren: listet offene Ereignisse (z.B. fehlgeschlagene Builds/Tests)
und markiert sie auf Wunsch als abgehandelt. Fuehrt selbst nichts aus.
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
            return "Zum Abhaken wird die Ereignis-id benoetigt."
        return (f"Ereignis #{eid} abgehakt." if mark_event_handled(eid)
                else f"Kein offenes Ereignis mit id {eid}.")

    if action == "list":
        evs = pending_events()
        if not evs:
            return "Keine offenen Ereignisse."
        return f"{len(evs)} offene(s) Ereignis(se):\n" + "\n".join(_fmt(e) for e in evs)

    return "Unbekannte Aktion. Erlaubt: list, dismiss."
