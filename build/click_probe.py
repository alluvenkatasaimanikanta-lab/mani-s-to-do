"""Click common buttons and screenshot after each click."""
import os
import sys
import tempfile
import time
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
from app.ui.theme import build_stylesheet  # noqa: E402


def main() -> int:
    app = QApplication(sys.argv)
    tmp = Path(tempfile.mkdtemp())
    db = Database(tmp / "probe.db")
    seed.seed_starter_data(db)
    ctx = AppContext(db)
    app.setStyleSheet(build_stylesheet(ctx.theme, ctx.accent))

    from app.ui.main_window import MainWindow

    window = MainWindow(db)
    window.resize(1400, 900)
    window.show()

    def settle(seconds: float = 0.6) -> None:
        end = time.time() + seconds
        while time.time() < end:
            app.processEvents()
            time.sleep(0.02)

    settle(1.2)
    out_dir = ROOT / "build"
    shots = 0

    def click_and_grab(label: str, button) -> None:
        nonlocal shots
        if not button.isEnabled() or not button.isVisible():
            return
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        settle(0.5)
        shots += 1
        path = out_dir / f"click_{shots:02d}_{label}.png"
        window.grab().save(str(path))
        print("clicked", label, "->", path.name)

    # sidebar navigation buttons
    for btn in window.sidebar.buttons[:4]:
        click_and_grab(btn.text().strip().replace(" ", "_"), btn)

    # habit completion + row actions on the habits page
    window.navigate_to(1)
    settle(0.8)
    page = window.stack.currentWidget()
    buttons = [b for b in page.findChildren(QPushButton) if b.isVisible()]
    scored = []
    for b in buttons:
        tip = b.toolTip().lower()
        text = b.text().strip().lower()
        if "history" in tip or "edit" in tip or "actions" in tip:
            continue
        if text in ("all", "active", "paused", "archived"):
            scored.append((text, b))
    for text, b in scored[:4]:
        click_and_grab("filter_" + text, b)

    # first habit's check circle
    checks = [b for b in page.findChildren(QPushButton)
              if b.isVisible() and not b.text().strip()
              and "history" not in b.toolTip().lower()
              and "edit" not in b.toolTip().lower()
              and "actions" not in b.toolTip().lower()]
    if checks:
        click_and_grab("habit_check", checks[0])

    print("shots", shots)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
