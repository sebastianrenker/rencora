"""core/proactive.py — producers for proactive events (part 8).

Runs a KNOWN command (e.g. a test or build command) and, on failure,
records an event in the events table. The assistant reads such events
via the 'events' tool and informs the user — it does not autonomously
run anything risky here (default: inform only).

Deliberately NOT exposed as a Gemini tool: running arbitrary commands
must not be controllable by the model. The caller is the scheduler or
the app with a fixed, predefined command.
"""

from __future__ import annotations

import subprocess

from database.db import record_event

_MAX_OUTPUT = 1500


def check_command(label: str, command: list[str] | str, cwd: str | None = None,
                  timeout: int = 600) -> dict:
    """Runs `command`. On a non-zero exit code an event 'command.failed'
    with truncated output is recorded. Returns a result dict:
    {ok, code, label, event_id}."""
    shell = isinstance(command, str)
    try:
        r = subprocess.run(
            command, cwd=cwd, shell=shell, capture_output=True, text=True,
            timeout=timeout,
        )
        code = r.returncode
        output = ((r.stdout or "") + "\n" + (r.stderr or "")).strip()
    except subprocess.TimeoutExpired:
        code, output = 124, f"'{label}' exceeded the time limit ({timeout}s)."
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
