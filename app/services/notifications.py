"""Windows desktop notifications through the system tray (works while minimised)."""
from __future__ import annotations

import logging

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

log = logging.getLogger(__name__)


class Notifier(QObject):
    """Wraps QSystemTrayIcon balloon messages (rendered as Win11 toasts)."""

    notified = Signal(str, str)

    def __init__(self) -> None:
        super().__init__()
        self.tray: QSystemTrayIcon | None = None
        self.enabled = True
        self.sound = True

    def attach(self, tray: QSystemTrayIcon) -> None:
        self.tray = tray
        if not QSystemTrayIcon.supportsMessages():
            log.warning("System tray messages are not supported on this system")

    def show(self, title: str, message: str, force: bool = False) -> None:
        log.info("Notification: %s - %s", title, message)
        self.notified.emit(title, message)
        if not self.enabled and not force:
            return
        try:
            if self.tray is not None and QSystemTrayIcon.supportsMessages():
                icon = self.tray.icon()
                self.tray.showMessage(title, message, icon, 10000)
            elif self.sound:
                QApplication.beep()
            if self.sound and self.tray is not None:
                QApplication.beep()
        except Exception:  # never let a notification crash the app
            log.exception("Failed to show notification")


notifier = Notifier()
