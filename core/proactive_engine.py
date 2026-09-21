"""
core/proactive_engine.py

NEW FILE - makes RENCORA proactive instead of only reactive.

So far RENCORA only speaks up when the user says something or calls a
tool. This file adds a background loop that periodically runs a set of
"checks" (CPU/RAM load, due reminders, new calendar events, etc.) and
lets RENCORA speak unprompted via session.speak() when a check finds
something worth reporting.

ARCHITECTURE:
- ProactiveEngine is completely standalone and does not know RencoraLive
  directly - at start() it only receives a `speak_fn` callback (e.g.
  rencora.speak) and an optional `hologram` reference. This keeps main.py
  minimally-invasively patchable: one import + one task in the existing
  TaskGroup.
- Each check is a single function with the signature
      def check(ctx: ProactiveContext) -> ProactiveEvent | None
  registered in CHECKS below. Adding new checks means: write a function,
  add it to CHECKS - done, no existing code is touched.
- Cooldowns per check prevent spam (e.g. not reminding about CPU load
  every 20s). Per-check state lives in ProactiveContext.state, which is
  preserved between runs.
- A simple "quiet mode" (quiet_hours) suppresses proactive messages at
  night without stopping the loop itself (checks keep running, they are
  just not spoken).

SAFETY / RESTRAINT:
- Proactive messages are ALWAYS short (see PROACTIVE_PREFIX in the prompt
  patch) and never interrupt an ongoing voice input/output (check
  `ctx.is_busy()` before each speak()).
- On any error in a single check, only that check is skipped - a broken
  check must never crash the whole engine.
"""

from __future__ import annotations

import json
import threading
import time
import traceback
from dataclasses import dataclass, field
from datetime import datetime, time as dtime
from pathlib import Path
from typing import Callable, Optional

try:
    import psutil
except ImportError:
    psutil = None


POLL_INTERVAL_SECONDS = 20
DEFAULT_QUIET_HOURS    = (dtime(23, 0), dtime(7, 30))

CONFIG_REL_PATH = Path("config") / "proactive_settings.json"


def _base_dir() -> Path:
    import sys
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


def _load_settings() -> dict:
    """
    Optional file config/proactive_settings.json, e.g.:
    {
      "enabled": true,
      "quiet_hours": ["23:00", "07:30"],
      "cpu_threshold_percent": 90,
      "cpu_sustained_seconds": 120,
      "disk_low_gb": 10
    }
    If the file or a field is missing, the defaults above apply.
    """
    path = _base_dir() / CONFIG_REL_PATH
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


@dataclass
class ProactiveEvent:
    """What a check wants to report."""
    message: str
    channel: str = "system"
    cooldown_seconds: int = 600
    priority: str = "normal"


@dataclass
class ProactiveContext:
    """Passed to every check. Holds shared state between runs."""
    state: dict = field(default_factory=dict)
    settings: dict = field(default_factory=dict)
    is_busy: Callable[[], bool] = lambda: False


def check_system_load(ctx: ProactiveContext) -> Optional[ProactiveEvent]:
    """Warns when the CPU is very high for a longer time (e.g. a hanging process)."""
    if psutil is None:
        return None

    threshold = ctx.settings.get("cpu_threshold_percent", 90)
    sustained = ctx.settings.get("cpu_sustained_seconds", 120)

    cpu = psutil.cpu_percent(interval=None)
    key = "_cpu_high_since"

    if cpu < threshold:
        ctx.state.pop(key, None)
        return None

    since = ctx.state.get(key)
    now = time.monotonic()
    if since is None:
        ctx.state[key] = now
        return None

    if now - since < sustained:
        return None

    return ProactiveEvent(
        message=(
            f"Heads up — CPU load has been above {threshold}% for over "
            f"{sustained // 60} minutes. Might be worth checking what's running."
        ),
        channel="system",
        cooldown_seconds=900,
    )


def check_low_disk(ctx: ProactiveContext) -> Optional[ProactiveEvent]:
    """Warns when there is little free space on the system drive."""
    if psutil is None:
        return None

    low_gb = ctx.settings.get("disk_low_gb", 10)
    try:
        usage = psutil.disk_usage(str(Path.home().anchor or "/"))
    except Exception:
        return None

    free_gb = usage.free / (1024 ** 3)
    if free_gb >= low_gb:
        return None

    return ProactiveEvent(
        message=(
            f"Your system drive is down to about {free_gb:.1f} GB free. "
            f"Want me to help clean something up?"
        ),
        channel="disk",
        cooldown_seconds=3600,
    )


def check_due_reminders(ctx: ProactiveContext) -> Optional[ProactiveEvent]:
    """
    Reads memory/long_term.json (the 'wishes'/'notes' category is not
    used for this by the existing reminder tool - reminders run via the
    OS scheduler and fire their own notify scripts). This check is
    therefore deliberately meant for a SECOND, lightweight class of
    reminders: things the user mentioned in passing that save_memory
    stores under category="due_items" (see the prompt patch).
    Expected format per entry:
        {"due_items": {"<key>": {"value": "...", "due_at": "2026-06-30T09:00:00"}}}
    """
    mem_path = _base_dir() / "memory" / "long_term.json"
    if not mem_path.exists():
        return None
    try:
        data = json.loads(mem_path.read_text(encoding="utf-8"))
    except Exception:
        return None

    due_items = data.get("due_items", {})
    if not isinstance(due_items, dict) or not due_items:
        return None

    now = datetime.now()
    fired_key = "_fired_due_items"
    fired = ctx.state.setdefault(fired_key, set())

    for key, entry in due_items.items():
        if key in fired or not isinstance(entry, dict):
            continue
        due_at_str = entry.get("due_at")
        if not due_at_str:
            continue
        try:
            due_at = datetime.fromisoformat(due_at_str)
        except ValueError:
            continue
        if now >= due_at:
            fired.add(key)
            return ProactiveEvent(
                message=f"Reminder — {entry.get('value', key)}",
                channel="reminder",
                cooldown_seconds=0,
                priority="high",
            )
    return None


def check_upcoming_calendar_event(ctx: ProactiveContext) -> Optional[ProactiveEvent]:
    """
    Reports calendar events that start in <=10 minutes.
    Uses actions/calendar_mail.py (see there), but silently falls back
    to "report nothing" if the calendar integration is not set up -
    this must never block the rest of the engine.
    """
    try:
        from actions.calendar_mail import get_upcoming_events
    except Exception:
        return None

    try:
        events = get_upcoming_events(within_minutes=10)
    except Exception:
        return None

    if not events:
        return None

    fired_key = "_fired_calendar_events"
    fired = ctx.state.setdefault(fired_key, set())

    for ev in events:
        ev_id = ev.get("id") or ev.get("summary")
        if ev_id in fired:
            continue
        fired.add(ev_id)
        when = ev.get("start_human", "soon")
        return ProactiveEvent(
            message=f"Just a heads up — \"{ev.get('summary', 'an event')}\" starts {when}.",
            channel="calendar",
            cooldown_seconds=0,
            priority="high",
        )
    return None


def check_unread_important_mail(ctx: ProactiveContext) -> Optional[ProactiveEvent]:
    """Reports new unread mails marked as important (see calendar_mail.py)."""
    try:
        from actions.calendar_mail import get_unread_important_mail
    except Exception:
        return None

    try:
        mails = get_unread_important_mail()
    except Exception:
        return None

    if not mails:
        return None

    fired_key = "_fired_mail_ids"
    fired = ctx.state.setdefault(fired_key, set())

    for mail in mails:
        mail_id = mail.get("id")
        if not mail_id or mail_id in fired:
            continue
        fired.add(mail_id)
        sender = mail.get("from", "someone")
        subject = mail.get("subject", "")
        return ProactiveEvent(
            message=f"New message from {sender}: {subject}".strip(),
            channel="mail",
            cooldown_seconds=0,
        )
    return None


CHECKS: list[Callable[[ProactiveContext], Optional[ProactiveEvent]]] = [
    check_due_reminders,
    check_upcoming_calendar_event,
    check_unread_important_mail,
    check_system_load,
    check_low_disk,
]


try:
    from actions.notification_watcher import check_pending_notifications
    CHECKS.append(check_pending_notifications)
except Exception:
    pass


class ProactiveEngine:
    """
    Drives the checks periodically. It is NOT started as its own thread,
    but as an asyncio task in the existing TaskGroup of
    RencoraLive.run() - this way it automatically shares the lifecycle
    with connect/reconnect and does not need to be managed separately on
    reconnect.
    """

    def __init__(
        self,
        speak_fn: Callable[[str], None],
        is_busy_fn: Callable[[], bool] = lambda: False,
        hologram_notify_fn: Optional[Callable[[str, str], None]] = None,
    ) -> None:
        self._speak_fn = speak_fn
        self._hologram_notify_fn = hologram_notify_fn
        settings = _load_settings()
        self._enabled = settings.get("enabled", True)
        self.ctx = ProactiveContext(settings=settings, is_busy=is_busy_fn)
        self._last_fired: dict[str, float] = {}
        self._quiet_start, self._quiet_end = self._parse_quiet_hours(settings)

    @staticmethod
    def _parse_quiet_hours(settings: dict) -> tuple[dtime, dtime]:
        raw = settings.get("quiet_hours")
        if not raw or len(raw) != 2:
            return DEFAULT_QUIET_HOURS
        try:
            start = dtime.fromisoformat(raw[0])
            end = dtime.fromisoformat(raw[1])
            return start, end
        except Exception:
            return DEFAULT_QUIET_HOURS

    def _in_quiet_hours(self) -> bool:
        now = datetime.now().time()
        start, end = self._quiet_start, self._quiet_end
        if start <= end:
            return start <= now <= end

        return now >= start or now <= end

    async def run_forever(self) -> None:
        """Async loop, hooked in as a task in main.py's TaskGroup."""
        import asyncio

        if not self._enabled:
            return

        while True:
            try:
                self._run_once()
            except Exception:
                traceback.print_exc()
            await asyncio.sleep(POLL_INTERVAL_SECONDS)

    def _run_once(self) -> None:
        if self.ctx.is_busy():
            return

        for check in CHECKS:
            try:
                event = check(self.ctx)
            except Exception:
                traceback.print_exc()
                continue

            if event is None:
                continue

            if event.priority != "high" and self._in_quiet_hours():
                continue

            last = self._last_fired.get(event.channel, 0.0)
            if time.monotonic() - last < event.cooldown_seconds:
                continue

            self._last_fired[event.channel] = time.monotonic()
            self._fire(event)

    def _fire(self, event: ProactiveEvent) -> None:
        print(f"[ProactiveEngine]  ({event.channel}) {event.message}")
        try:
            self._speak_fn(event.message)
        except Exception:
            traceback.print_exc()

        if self._hologram_notify_fn:
            try:
                self._hologram_notify_fn(event.message, event.channel)
            except Exception:
                pass
