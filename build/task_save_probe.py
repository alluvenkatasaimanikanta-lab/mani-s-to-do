"""Probe: does TaskDialog really save, and what appears on a habit check?"""
import os
import sys
import tempfile
import time
import traceback
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "windows")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QPushButton  # noqa: E402

from app.db import Database  # noqa: E402
from app.services import seed  # noqa: E402
from app.ui.context import AppContext  # noqa: E402
from app.ui.dialogs import TaskDialog  # noqa: E402
from app.ui.theme import build_stylesheet  # noqa: E402


def main() -> int:
    app = QApplication(sys.argv)
    tmp = Path(tempfile.mkdtemp())
    db = Database(tmp / "probe.db")
    seed.seed_starter_data(db)
    ctx = AppContext(db)
    app.setStyleSheet(build_stylesheet(ctx.theme, ctx.accent))

    print("tasks before:", len(db.tasks()))

    dialog = TaskDialog(ctx)
    dialog.title_edit.setText("Probe task alpha")
    try:
        dialog.accept()
        print("accept() returned, dialog result:", dialog.result(),
              "visible:", dialog.isVisible())
    except Exception:
        traceback.print_exc()

    tasks = db.tasks()
    print("tasks after:", len(tasks))
    print("titles:", [t["title"] for t in tasks])
    fresh = Database(tmp / "probe.db")
    print("titles after reopen:", [t["title"] for t in fresh.tasks()])

    # --- what appears when a habit row's check button is clicked?
    from app.ui.main_window import MainWindow

    window = MainWindow(db)
    window.resize(1400, 900)
    window.show()
    window.navigate_to(1)

    def settle(seconds: float = 0.8) -> None:
        end = time.time() + seconds
        while time.time() < end:
            app.processEvents()
            time.sleep(0.02)

    settle(1.0)
    page = window.stack.currentWidget()
    checks = [b for b in page.findChildren(QPushButton)
              if b.isVisible() and not b.text().strip()
              and "history" not in b.toolTip().lower()
              and "edit" not in b.toolTip().lower()
              and "actions" not in b.toolTip().lower()]
    print("check buttons:", len(checks))
    if checks:
        QTest.mouseClick(checks[0], Qt.MouseButton.LeftButton)
        settle(1.0)
    tops = [w for w in app.topLevelWidgets() if w.isVisible()]
    print("visible top-level windows:", [type(w).__name__ for w in tops])
    toasts = [w for w in window.findChildren(object)
              if type(w).__name__ == "Toast" and w.isVisible()]
    for toast in toasts:
        print("toast:", toast.geometry(), toast.isVisible())
    window.grab().save(str(ROOT / "build" / "probe_after_check.png"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
