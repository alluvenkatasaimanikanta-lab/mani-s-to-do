"""Offscreen UI smoke test: builds every page and dialog, exercises core actions."""
from __future__ import annotations

import os
import sys
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtWidgets import QApplication  # noqa: E402

from app.db import Database  # noqa: E402
from app.services import seed  # noqa: E402
from app.ui.context import AppContext  # noqa: E402
from app.ui.theme import build_stylesheet  # noqa: E402

errors: list[str] = []


def check(label: str, fn) -> None:
    try:
        fn()
        print(f"  ok    {label}")
    except Exception as exc:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        errors.append(f"{label}: {exc}")
        print(f"  FAIL  {label} -> {exc}")


def main() -> int:
    app = QApplication(sys.argv)
    tmp = Path(tempfile.mkdtemp())
    db = Database(tmp / "smoke.db")
    seed.seed_starter_data(db)
    ctx = AppContext(db)
    app.setStyleSheet(build_stylesheet(ctx.theme, ctx.accent))

    from app.ui.main_window import MainWindow

    window = MainWindow(db)
    window.resize(1400, 900)
    window.show()

    def build_all_pages() -> None:
        for i in range(window.stack.count()):
            window.navigate_to(i)
            app.processEvents()

    check("main window builds all 9 pages", build_all_pages)

    def screenshot() -> None:
        window.navigate_to(0)
        # let layout settle and value animations finish before grabbing
        deadline = time.time() + 1.6
        while time.time() < deadline:
            app.processEvents()
            time.sleep(0.03)
        pix = window.grab()
        out = Path("build/ui_dashboard.png")
        out.parent.mkdir(exist_ok=True)
        pix.save(str(out))
        print("      saved", out)

    check("dashboard screenshots", screenshot)

    def charts_exist() -> None:
        from app.ui.charts import (DonutChart, HabitBarsChart, ProductivityChart,
                                   StreakHistoryChart, TrendChart, VolumeChart)
        ctx.refresh()
        app.processEvents()
        prod = ProductivityChart(ctx)
        prod.refresh()
        trend = TrendChart(ctx)
        trend.refresh()
        donut = DonutChart(ctx, "t")
        donut.set_parts([("Done", 3), ("Open", 2)])
        bars = HabitBarsChart(ctx)
        bars.refresh()
        vol = VolumeChart(ctx)
        vol.refresh()
        streak = StreakHistoryChart(ctx)
        streak.refresh()

    check("charts render", charts_exist)

    def dialogs() -> None:
        from app.ui.dialogs import (GoalDialog, HabitDialog, HabitHistoryDialog,
                                    ReminderDialog, RoutineItemDialog,
                                    TaskDialog)
        habit = db.habits()[0]
        d1 = HabitDialog(ctx)
        d1.name.setText("UI test habit")
        assert d1.values()["name"] == "UI test habit"
        d1.close()
        d2 = HabitDialog(ctx, dict(habit))
        d2.close()
        d3 = TaskDialog(ctx)
        d3.title_edit.setText("UI test task")
        d3.close()
        d4 = TaskDialog(ctx, dict(db.tasks()[0]) if db.tasks() else None)
        d4.close()
        d5 = GoalDialog(ctx)
        d5.title_edit.setText("UI goal")
        d5.close()
        d6 = ReminderDialog(ctx)
        d6.close()
        d7 = RoutineItemDialog(ctx, db.routines()[0]["id"])
        d7.close()
        d8 = HabitHistoryDialog(ctx, dict(habit))
        d8.close()

    check("all dialogs construct", dialogs)

    def toggle_habit() -> None:
        habit = db.habits()[0]
        from app.ui.widgets import HabitRow
        row = HabitRow(ctx, habit)
        row._toggle_today()
        assert db.habit_log(habit["id"], __import__("app.config", fromlist=["today"]).today().isoformat())
        row._toggle_today()
        assert db.habit_log(habit["id"], __import__("app.config", fromlist=["today"]).today().isoformat()) is None

    check("habit row toggles completion both ways", toggle_habit)

    def toggle_task() -> None:
        if not db.tasks():
            from app.config import today
            db.add_task({"title": "smoke task", "due_date": today().isoformat()})
        task = db.tasks()[0]
        from app.ui.widgets import TaskRow
        row = TaskRow(ctx, task)
        before = bool(task["completed"])
        row._toggle()
        assert bool(db.task(task["id"])["completed"]) != before

    check("task row toggles completion", toggle_task)

    def reminders() -> None:
        from app.services.reminders import ReminderService
        from app.config import today
        service = ReminderService(db)
        stamp = datetime.now().strftime("%H:%M")
        rid = db.add_reminder({"title": "smoke reminder", "time": stamp})
        service.check_at(datetime.now())
        assert db.already_fired(f"reminder:{rid}:{today().isoformat()}")
        service.check_at(datetime.now())
        assert db.scalar("SELECT COUNT(*) FROM reminder_fires") >= 1

    check("reminder engine fires once per day", reminders)

    def themes() -> None:
        for theme in ("light", "dark"):
            ctx.set_theme(theme)
            window.apply_appearance()
            app.processEvents()
            window.navigate_to(0)
            app.processEvents()

    check("theme switching rebuilds the UI", themes)

    def settings_page() -> None:
        window.navigate_to(8)
        app.processEvents()
        page = window.stack.currentWidget()
        assert page.__class__.__name__ == "SettingsPage"

    check("settings page reachable", settings_page)

    def settle(seconds: float = 0.5) -> None:
        end = time.time() + seconds
        while time.time() < end:
            app.processEvents()
            time.sleep(0.02)

    def scroll_survives_refresh() -> None:
        window.navigate_to(1)  # My Habits
        settle(0.6)  # let the layout compute the scroll range
        page = window.stack.currentWidget()
        area = page._area
        assert area is not None, "page has no scroll area"
        area.scroll_to(area.verticalScrollBar().maximum())
        app.processEvents()
        before = area.verticalScrollBar().value()
        assert before > 0, f"page did not scroll (max={area.verticalScrollBar().maximum()})"
        ctx.refresh()  # exactly what toggling a habit emits
        settle(0.3)
        after = page._area.verticalScrollBar().value()
        assert after == before, f"scroll jumped {before} -> {after} on refresh"

    check("scroll position survives a data refresh", scroll_survives_refresh)

    def hover_actions() -> None:
        from PySide6.QtCore import QEvent, QPointF
        from PySide6.QtGui import QEnterEvent

        from app.ui.widgets import HabitRow, TaskRow
        habit = db.habits()[0]
        row = HabitRow(ctx, habit)
        point = QPointF(1, 1)
        row.enterEvent(QEnterEvent(point, point, point))
        assert not row.edit_btn.icon().isNull(), "edit action has no icon"
        assert not row.history_btn.icon().isNull(), "history action has no icon"
        row.leaveEvent(QEvent(QEvent.Type.Leave))
        task = db.tasks()[0] if db.tasks() else None
        if task is not None:
            trow = TaskRow(ctx, task)
            trow.enterEvent(QEnterEvent(point, point, point))
            assert trow.edit_btn is not None and not trow.edit_btn.icon().isNull()
            trow.leaveEvent(QEvent(QEvent.Type.Leave))
        row.deleteLater()

    check("habit/task hover actions have icons", hover_actions)

    def dialog_save_button() -> None:
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest

        from app.ui.dialogs import HabitDialog, TaskDialog

        before = len(db.tasks())
        dialog = TaskDialog(ctx)
        dialog.title_edit.setText("Saved by the button")
        QTest.mouseClick(dialog.save_btn, Qt.MouseButton.LeftButton)
        assert len(db.tasks()) == before + 1, "Save button did not create the task"
        assert not dialog.isVisible(), "dialog stayed open after saving"

        habit_dialog = HabitDialog(ctx)
        habit_dialog.name.setText("Saved habit button")
        QTest.mouseClick(habit_dialog.save_btn, Qt.MouseButton.LeftButton)
        names = [h["name"] for h in db.habits(include_archived=True)]
        assert "Saved habit button" in names, f"Save button did not create the habit: {names}"

    check("Save button writes tasks and habits to the database", dialog_save_button)

    def navigate_all_again() -> None:
        for i in range(window.stack.count()):
            window.navigate_to(i)
            app.processEvents()

    check("navigation after theme change", navigate_all_again)

    window.hide()
    db.close()
    print()
    if errors:
        print("FAILURES:")
        for err in errors:
            print(" -", err)
        return 1
    print("UI smoke test passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
