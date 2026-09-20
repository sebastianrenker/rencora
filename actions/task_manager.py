"""actions/task_manager.py — user-facing task/automation management
(part 9). Thin handler over the persistent todo functions in
database/db.py. Actions: create | list | update | complete | delete.

The return value is always a short, speakable text (like the other tools).
"""

from __future__ import annotations

from database.db import (
    create_todo, list_todos, get_todo, update_todo, complete_todo, delete_todo,
)

_PRIO = {0: "low", 1: "normal", 2: "high", 3: "urgent"}


def _fmt(t: dict) -> str:
    prio = _PRIO.get(t.get("priority", 1), "normal")
    line = f"#{t['id']} [{t['status']}/{prio}] {t['title']}"
    dep = t.get("depends_on")
    if dep:
        d = get_todo(dep)
        if d and d["status"] != "done":
            line += f" (blocked by #{dep})"
    if t.get("due_at"):
        line += f" — due {t['due_at']}"
    if t.get("recurrence"):
        line += f" — recurring ({t['recurrence']})"
    return line


def _as_int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def task_manager(parameters=None, player=None) -> str:
    p = parameters or {}
    action = str(p.get("action", "list")).strip().lower()

    if action == "create":
        title = (p.get("title") or "").strip()
        if not title:
            return "The task title is missing for creation."
        try:
            tid = create_todo(
                title=title,
                details=p.get("details"),
                priority=_as_int(p.get("priority")) if p.get("priority") is not None else 1,
                parent_id=_as_int(p.get("parent_id")),
                depends_on=_as_int(p.get("depends_on")),
                due_at=p.get("due_at"),
                recurrence=p.get("recurrence"),
            )
        except ValueError as e:
            return f"Task could not be created: {e}"
        kind = "Subtask" if p.get("parent_id") else "Task"
        return f"{kind} #{tid} created: {title}"

    if action == "list":
        status = p.get("status")
        parent = _as_int(p.get("parent_id"))
        todos = list_todos(
            status=status,
            include_done=bool(p.get("include_done")),
            parent_id=parent,
        )
        if not todos:
            return "No matching tasks."
        head = f"{len(todos)} task(s):"
        return head + "\n" + "\n".join(_fmt(t) for t in todos)

    if action in ("update", "complete", "delete"):
        tid = _as_int(p.get("id"))
        if tid is None:
            return "The task id is required for this."
        if not get_todo(tid):
            return f"No task with id {tid} found."

        if action == "delete":
            return f"Task #{tid} deleted." if delete_todo(tid) else \
                   f"Task #{tid} could not be deleted."

        if action == "complete":
            complete_todo(tid)
            done = get_todo(tid)
            msg = f"Task #{tid} marked as done."
            rec = (done or {}).get("recurrence")
            if rec:
                new_id = create_todo(
                    title=done["title"], details=done.get("details"),
                    priority=done.get("priority", 1), recurrence=rec,
                    due_at=done.get("due_at"),
                )
                msg += f" Next occurrence created as #{new_id}."
            return msg

        # update
        fields = {k: p[k] for k in
                  ("title", "details", "status", "priority", "parent_id",
                   "depends_on", "due_at", "recurrence") if k in p}
        if not fields:
            return "No updatable fields provided."
        try:
            update_todo(tid, **fields)
        except ValueError as e:
            return f"Update failed: {e}"
        return f"Task #{tid} updated."

    return ("Unknown action. Allowed: create, list, update, complete, delete.")
