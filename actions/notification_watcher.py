"""
actions/notification_watcher.py

NEW FILE - captures Windows notifications (toasts: mail, Teams,
WhatsApp Desktop, etc.) and lets RENCORA summarize/read them out.
Complements computer_settings.py (which EXECUTES OS actions) with the
reverse direction: RECEIVING OS events.

PLATFORM REALITY (important, since requirements.txt supports
Windows/macOS/Linux at the same time):
- Windows: uses the UserNotificationListener API from winrt
  (package: winrt-Windows.UI.Notifications.Management +
  winrt-Windows.UI.Notifications). Requires a one-time user
  approval (on the first call Windows asks "App X wants to access
  notifications" - that is an OS dialog, not RENCORA code).
- macOS/Linux: there is no stable, documented system API to read
  foreign toasts programmatically (macOS deliberately blocks this for
  privacy reasons, Linux depends on the respective notification daemon).
  The watcher disables itself there automatically and reports that
  once in the log - no crash, no vague malfunction.

This keeps the module safely importable on all three platforms;
it only actually delivers data on Windows.

INTEGRATION:
- Does NOT run as a main.py tool (there is nothing to "call" - it is a
  passive listener), but is started once like hologram_bridge via
  `NotificationWatcher().start()` in main() (see PATCH_main.py.txt).
- Incoming notifications are NOT read aloud immediately (that would be
  extremely annoying at, e.g., 20 mails/hour). Instead they land in a
  short queue that the proactive_engine check
  `check_pending_notifications` periodically summarizes in a bundle -
  see `drain_pending()` below, which is meant for exactly that.
- A simple filter list (NOISY_APPS) suppresses app categories that
  experience shows only produce noise (e.g. download progress).
"""

from __future__ import annotations

import platform
import queue
import threading
import time
from dataclasses import dataclass
from typing import Optional


NOISY_APPS = {"Windows Security", "Windows-Sicherheit", "Microsoft Store"}
MAX_QUEUE = 50


@dataclass
class CapturedNotification:
    app: str
    title: str
    body: str
    ts: float


class NotificationWatcher:
    """Singleton-like, as hologram_bridge: one instance per process."""

    def __init__(self) -> None:
        self._queue: "queue.Queue[CapturedNotification]" = queue.Queue(maxsize=MAX_QUEUE)
        self._thread: Optional[threading.Thread] = None
        self._stop_requested = threading.Event()
        self._supported = platform.system() == "Windows"
        self._warned_unsupported = False

    def start(self) -> None:
        if not self._supported:
            if not self._warned_unsupported:
                print(
                    "[NotificationWatcher] ℹ Notification capture is only "
                    "available on Windows — disabled on this platform."
                )
                self._warned_unsupported = True
            return

        if self._thread is not None and self._thread.is_alive():
            return

        self._stop_requested.clear()
        self._thread = threading.Thread(
            target=self._run_windows, daemon=True, name="NotificationWatcherThread"
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop_requested.set()
        if self._thread is not None:
            self._thread.join(timeout=2)

    def drain_pending(self) -> list[CapturedNotification]:
        """
        Fetches all currently waiting notifications from the queue
        (non-blocking) - meant for a periodic check in
        core/proactive_engine.py, NOT for immediate 1:1 read-out.
        """
        items: list[CapturedNotification] = []
        while True:
            try:
                items.append(self._queue.get_nowait())
            except queue.Empty:
                break
        return items


    def _run_windows(self) -> None:
        try:
            self._listen_windows_loop()
        except ImportError:
            print(
                "[NotificationWatcher] ℹ Package 'winrt' not installed — "
                "run: pip install winrt-Windows.UI.Notifications.Management "
                "winrt-Windows.UI.Notifications  (optional feature, RENCORA "
                "works fine without it)."
            )
        except Exception as e:
            print(f"[NotificationWatcher]  Disabled after error: {e}")

    def _listen_windows_loop(self) -> None:


        from winrt.windows.ui.notifications.management import (
            UserNotificationListener,
            UserNotificationListenerAccessStatus,
        )

        listener = UserNotificationListener.get_current()
        access = listener.request_access_async().get()

        if access != UserNotificationListenerAccessStatus.ALLOWED:
            print(
                "[NotificationWatcher]  Notification access not granted. "
                "Allow it in Windows Settings → Privacy → Notifications if "
                "you want RENCORA to read incoming toasts."
            )
            return

        print("[NotificationWatcher]  Listening for Windows notifications.")
        seen_ids: set[int] = set()

        while not self._stop_requested.is_set():
            try:
                notifications = listener.get_notifications_async(0x07).get()
                for notif in notifications:
                    notif_id = notif.id
                    if notif_id in seen_ids:
                        continue
                    seen_ids.add(notif_id)

                    app_name = notif.app_info.display_info.display_name if notif.app_info else "Unknown"
                    if app_name in NOISY_APPS:
                        continue

                    title, body = self._extract_text(notif)
                    self._enqueue(CapturedNotification(app=app_name, title=title, body=body, ts=time.time()))


                if len(seen_ids) > 500:
                    seen_ids.clear()

            except Exception as e:
                print(f"[NotificationWatcher]  Poll error (continuing): {e}")

            time.sleep(4)

    @staticmethod
    def _extract_text(notif) -> tuple[str, str]:
        try:
            binding = notif.notification.visual.get_binding(
                notif.notification.visual.bindings[0].template
            ) if notif.notification.visual.bindings else None
            texts = [t.text for t in binding.get_text_elements()] if binding else []
            title = texts[0] if len(texts) > 0 else ""
            body = " ".join(texts[1:]) if len(texts) > 1 else ""
            return title, body
        except Exception:
            return "", ""

    def _enqueue(self, item: CapturedNotification) -> None:
        try:
            self._queue.put_nowait(item)
        except queue.Full:
            try:
                self._queue.get_nowait()
                self._queue.put_nowait(item)
            except queue.Empty:
                pass


notification_watcher = NotificationWatcher()


def check_pending_notifications(ctx) -> Optional["ProactiveEvent"]:  # noqa: F821 (type for docs only)
    """
    Check function for the core/proactive_engine.py CHECKS list. Bundles
    all notifications accumulated since the last run into ONE short
    message instead of reading each one out individually.

    Wiring into proactive_engine.py:
        from actions.notification_watcher import check_pending_notifications
        CHECKS.append(check_pending_notifications)
    (see PATCH_proactive_engine_checks.txt for the exact diff)
    """
    from core.proactive_engine import ProactiveEvent

    pending = notification_watcher.drain_pending()
    if not pending:
        return None

    if len(pending) == 1:
        n = pending[0]
        message = f"Notification from {n.app}: {n.title} {n.body}".strip()
    else:
        apps = ", ".join(sorted({n.app for n in pending}))
        message = f"You've got {len(pending)} new notifications — from {apps}."


    try:
        from core.hologram_bridge import hologram_bridge
        hologram_bridge.send_notification(message, level="info")
    except Exception:
        pass

    return ProactiveEvent(message=message, channel="notification", cooldown_seconds=0)
