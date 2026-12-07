"""Shared application context passed to every page."""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from ..config import today
from ..services import gamification
from ..services.notifications import notifier


class AppContext(QObject):
    data_changed = Signal()
    toast = Signal(str, str)
    badges_earned = Signal(object)
    navigate = Signal(int)
    appearance_changed = Signal()
    restore_requested = Signal(str)

    def __init__(self, db):
        super().__init__()
        self.db = db
        self.theme = db.get_setting("theme", "dark") or "dark"
        self.accent = db.get_setting("accent", "#6c8cff") or "#6c8cff"
        notifier.enabled = db.get_bool("notifications", True)
        notifier.sound = db.get_bool("notify_sound", True)
        notifier.notified.connect(self.toast.emit)

    # ------------------------------------------------------------- helpers
    def set_theme(self, theme: str) -> None:
        self.theme = theme
        self.db.set_setting("theme", theme)

    def set_accent(self, accent: str) -> None:
        self.accent = accent
        self.db.set_setting("accent", accent)

    def refresh(self) -> None:
        self.db.refresh_daily_stats(today().isoformat())
        self.data_changed.emit()

    def notify(self, title: str, message: str) -> None:
        notifier.show(title, message, force=True)

    def celebrate(self) -> None:
        """Checks badges and reports newly earned ones."""
        new = gamification.check_awards(self.db)
        if new:
            self.badges_earned.emit(new)
