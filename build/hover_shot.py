"""Render the habits page with one row hovered, to check hover actions."""
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "windows")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QPointF  # noqa: E402
from PySide6.QtGui import QEnterEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app.db import Database  # noqa: E402
from app.services import seed  # noqa: E402
from app.ui.context import AppContext  # noqa: E402
from app.ui.theme import build_stylesheet  # noqa: E402
from app.ui.widgets import HabitRow  # noqa: E402


def main() -> int:
    app = QApplication(sys.argv)
    tmp = Path(tempfile.mkdtemp())
    db = Database(tmp / "hover.db")
    seed.seed_starter_data(db)
    ctx = AppContext(db)
    app.setStyleSheet(build_stylesheet(ctx.theme, ctx.accent))

    from app.ui.main_window import MainWindow

    window = MainWindow(db)
    window.resize(1400, 900)
    window.show()
    window.navigate_to(1)

    def settle(seconds: float) -> None:
        end = time.time() + seconds
        while time.time() < end:
            app.processEvents()
            time.sleep(0.02)

    settle(1.4)
    page = window.stack.currentWidget()
    rows = page.findChildren(HabitRow)
    print("habit rows:", len(rows))
    point = QPointF(10, 10)
    for row in rows[:1]:
        row.enterEvent(QEnterEvent(point, point, point))
    settle(0.5)
    out = ROOT / "build" / "ui_habits_hover.png"
    window.grab().save(str(out))
    print("saved", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
