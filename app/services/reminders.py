"""Background reminder engine.

A single QTimer ticks every 20 seconds and fires:
  * user reminders (once / daily / weekdays / weekly),
  * habit reminders for habits still pending today,
  * task reminders ahead of their deadline,
  * routine activity reminders.
Every firing is recorded so nothing is ever shown twice in a day.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta

from PySide6.QtCore import QObject, QTimer

from ..config import today
from .notifications import notifier
from .streak import is_scheduled

log = logging.getLogger(__name__)


class ReminderService(QObject):
    def __init__(self, db):
        super().__init__()
        self.db = db
        self.timer = QTimer(self)
        self.timer.setInterval(20_000)
        self.timer.timeout.connect(self.tick)
        self._last_day = today().isoformat()

    def start(self) -> None:
        self.timer.start()
        self.tick()

    def stop(self) -> None:
        self.timer.stop()

    # ------------------------------------------------------------------ ticks
    def tick(self) -> None:
        now = datetime.now()
        day = now.date().isoformat()
        if day != self._last_day:
            self._last_day = day
            self.db.refresh_daily_stats(day)
        try:
            self._check_reminders(now)
            self._check_habits(now)
            self._check_tasks(now)
            self._check_routines(now)
        except Exception:
            log.exception("Reminder tick failed")

    def _fire(self, key: str, title: str, message: str) -> None:
        if self.db.already_fired(key):
            return
        self.db.mark_fired(key)
        notifier.show(title, message)

    # -------------------------------------------------------------- reminders
    def _check_reminders(self, now: datetime) -> None:
        if not self.db.get_bool("notifications", True):
            return
        stamp = now.strftime("%H:%M")
        for r in self.db.reminders(only_enabled=True):
            if (r["time"] or "").strip() != stamp:
                continue
            rule = r["repeat"]
            if rule == "weekdays" and now.weekday() >= 5:
                continue
            if rule == "weekly" and now.isoweekday() != int(r["weekday"] or 1):
                continue
            self._fire(f"reminder:{r['id']}:{now.date()}", r["title"],
                       r["message"] or "It's time for your reminder.")

    # ----------------------------------------------------------------- habits
    def _check_habits(self, now: datetime) -> None:
        if not (self.db.get_bool("notifications", True)
                and self.db.get_bool("notify_habits", True)):
            return
        stamp = now.strftime("%H:%M")
        logs = self.db.logs_for_date(now.date().isoformat())
        pending = []
        for h in self.db.habits():
            if h["status"] != "active":
                continue
            if not is_scheduled(dict(h), now.date()):
                continue
            row = logs.get(h["id"])
            if row and row["status"] == "done":
                continue
            if (h["reminder_time"] or "").strip() == stamp:
                pending.append(h["name"])
        if pending:
            names = ", ".join(pending[:3])
            more = "" if len(pending) <= 3 else f" and {len(pending) - 3} more"
            notifier.show("Habits still open", f"Remember to complete: {names}{more}.")

    # ------------------------------------------------------------------ tasks
    def _check_tasks(self, now: datetime) -> None:
        if not (self.db.get_bool("notifications", True)
                and self.db.get_bool("notify_tasks", True)):
            return
        lead = int(self.db.get_setting("reminder_lead_minutes", "30") or 30)
        day = now.date().isoformat()
        for t in self.db.q("SELECT * FROM tasks WHERE completed = 0"):
            due = t["due_date"] or ""
            if not due:
                continue
            time_str = (t["due_time"] or "").strip()
            if not time_str:
                continue
            try:
                due_dt = datetime.strptime(f"{due} {time_str}", "%Y-%m-%d %H:%M")
            except ValueError:
                continue
            remind_at = due_dt - timedelta(minutes=lead)
            key = f"task:{t['id']}:{due}"
            if now >= remind_at and now < due_dt + timedelta(hours=1):
                if not self.db.already_fired(key):
                    label = (f"Due at {time_str}" if lead <= 0
                             else f"Due in {lead} minutes ({time_str})")
                    self._fire(key, "Upcoming task", f"{t['title']} \u2014 {label}")
        # overdue digests at 09:00
        if now.strftime("%H:%M") == "09:00":
            overdue = self.db.scalar(
                "SELECT COUNT(*) FROM tasks WHERE completed = 0 AND due_date != '' "
                "AND due_date < ?", (day,))
            if overdue:
                self._fire(f"overdue:{day}", "Overdue tasks",
                           f"You have {overdue} overdue task(s). Open Momentum to review.")

    # --------------------------------------------------------------- routines
    def _check_routines(self, now: datetime) -> None:
        if not (self.db.get_bool("notifications", True)
                and self.db.get_bool("notify_routines", True)):
            return
        stamp = now.strftime("%H:%M")
        for item in self.db.q("SELECT * FROM routine_items"):
            if (item["reminder_time"] or "").strip() != stamp:
                continue
            if self.db.routine_done(item["id"]):
                continue
            self._fire(f"routine:{item['id']}:{now.date()}", "Routine reminder",
                       item["title"])

    # ------------------------------------------------------------------ tests
    def check_at(self, moment: datetime) -> None:
        """Helper used by the self-test to simulate a tick at a given moment."""
        self._check_reminders(moment)
        self._check_habits(moment)
        self._check_tasks(moment)
        self._check_routines(moment)
