"""core/proactive.py — Produzenten fuer proaktive Ereignisse (Teil 8).

Fuehrt einen BEKANNTEN Befehl aus (z.B. Test- oder Build-Kommando) und legt bei
Fehlschlag ein Ereignis in der events-Tabelle ab. Der Assistent liest solche
Ereignisse ueber das 'events'-Tool und informiert den Nutzer — er fuehrt hier
selbst nichts Riskantes autonom aus (Standard: nur informieren).

Bewusst NICHT als Gemini-Tool exponiert: das Ausfuehren beliebiger Befehle soll
nicht vom Modell steuerbar sein. Aufrufer ist der Scheduler oder die App mit
einem fest hinterlegten Kommando.
"""

from __future__ import annotations

import subprocess

from database.db import record_event

_MAX_OUTPUT = 1500


def check_command(label: str, command: list[str] | str, cwd: str | None = None,
                  timeout: int = 600) -> dict:
    """Fuehrt `command` aus. Bei Nicht-Null-Exitcode wird ein Ereignis
    'command.failed' mit gekuerzter Ausgabe abgelegt. Gibt ein Ergebnis-Dict
    zurueck: {ok, code, label, event_id}."""
    shell = isinstance(command, str)
    try:
        r = subprocess.run(
            command, cwd=cwd, shell=shell, capture_output=True, text=True,
            timeout=timeout,
        )
        code = r.returncode
        output = ((r.stdout or "") + "\n" + (r.stderr or "")).strip()
    except subprocess.TimeoutExpired:
        code, output = 124, f"'{label}' hat das Zeitlimit ({timeout}s) ueberschritten."
    except FileNotFoundError as e:
        code, output = 127, str(e)

    if code == 0:
        return {"ok": True, "code": 0, "label": label, "event_id": None}

    event_id = record_event("command.failed", {
        "label": label,
        "code": code,
        "output_tail": output[-_MAX_OUTPUT:],
    })
    return {"ok": False, "code": code, "label": label, "event_id": event_id}
