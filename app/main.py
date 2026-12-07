"""Application entry point."""
from __future__ import annotations

import logging
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMessageBox

from .config import APP_NAME, APP_VERSION, LOG_PATH, ORG_NAME
from .db import get_db
from .services import backup, seed
from .ui import icons
from .ui.main_window import MainWindow
from .ui.theme import build_stylesheet


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(LOG_PATH, encoding="utf-8"),
            logging.StreamHandler(sys.stderr),
        ],
    )


SERVER_NAME = "Momentum-single-instance"


def _raise_existing_instance() -> bool:
    """True when another Momentum is already running (and was told to show)."""
    socket = QLocalSocket()
    socket.connectToServer(SERVER_NAME)
    if not socket.waitForConnected(300):
        return False
    socket.write(b"show")
    socket.waitForBytesWritten(300)
    socket.disconnectFromServer()
    return True


def main() -> int:
    configure_logging()
    log = logging.getLogger("momentum")
    log.info("Starting %s v%s", APP_NAME, APP_VERSION)

    if hasattr(Qt, "HighDpiScaleFactorRoundingPolicy"):
        QApplication.setHighDpiScaleFactorRoundingPolicy(
            Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setOrganizationName(ORG_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setStyle("Fusion")
    font = QFont("Segoe UI Variable Text")
    font.setPointSize(10)
    app.setFont(font)
    app.setWindowIcon(icons.app_icon())

    # One process per database: several copies fight over the same SQLite file
    # and one of them silently loses writes.
    if _raise_existing_instance():
        log.info("Momentum is already running; asked the existing window to show")
        return 0
    QLocalServer.removeServer(SERVER_NAME)
    server = QLocalServer(app)
    server.listen(SERVER_NAME)

    try:
        db = get_db()
        seed.seed_starter_data(db)
        for habit in db.habits(include_archived=True):
            db.recalc_streak(habit["id"])
        db.refresh_daily_stats()
        backup.auto_backup_if_due(db)
        app.setStyleSheet(build_stylesheet(db.get_setting("theme", "dark") or "dark",
                                           db.get_setting("accent", "#6c8cff")))
        window = MainWindow(db)
        if "--minimized" in sys.argv:
            window.show_minimized()
        else:
            window.show()

        def _activate() -> None:
            while server.hasPendingConnections():
                conn = server.nextPendingConnection()
                conn.readAll()
                conn.disconnectFromServer()
                conn.deleteLater()
            window.showNormal()
            window.raise_()
            window.activateWindow()

        server.newConnection.connect(_activate)
        return app.exec()
    except Exception as exc:  # never die silently
        log.exception("Fatal error during startup")
        box = QMessageBox()
        box.setWindowTitle(f"{APP_NAME} could not start")
        box.setText(str(exc))
        box.setDetailedText(f"Log file: {LOG_PATH}")
        box.setIcon(QMessageBox.Icon.Critical)
        box.exec()
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
