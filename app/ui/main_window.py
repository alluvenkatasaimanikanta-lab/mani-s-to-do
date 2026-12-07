"""Main application window: sidebar navigation, tray, toasts and reminders."""
from __future__ import annotations

import logging
from datetime import date, datetime

from PySide6.QtCore import QPoint, QSize, QTimer, Qt
from PySide6.QtGui import QAction, QColor, QPainter, QPixmap
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QMainWindow,
                               QMenu, QPushButton, QStackedWidget,
                               QSystemTrayIcon, QVBoxLayout, QWidget)

from ..config import APP_NAME, APP_VERSION, MONTHS, WEEKDAYS, WEEKDAYS_FULL
from ..db import Database
from ..services import backup as backup_service
from ..services.notifications import notifier
from ..services.reminders import ReminderService
from ..services.streak import perfect_day_streak
from . import icons
from .context import AppContext
from .dialogs import HabitDialog, GoalDialog, ReminderDialog, TaskDialog
from .pages.analytics import AnalyticsPage
from .pages.calendar_page import CalendarPage
from .pages.dashboard import DashboardPage
from .pages.goals import GoalsPage
from .pages.habits import HabitsPage
from .pages.notes import NotesPage
from .pages.routine import RoutinePage
from .pages.settings import SettingsPage
from .pages.tasks import TasksPage
from .theme import build_stylesheet, hex_to_rgba, tokens
from .widgets import Sidebar, Toast, icon_button, primary_button

log = logging.getLogger(__name__)

PAGE_CLASSES = [DashboardPage, HabitsPage, TasksPage, CalendarPage, RoutinePage,
                GoalsPage, AnalyticsPage, NotesPage, SettingsPage]


class MainWindow(QMainWindow):
    def __init__(self, db: Database):
        super().__init__()
        self.ctx = AppContext(db)
        self.setWindowTitle(f"{APP_NAME} \u2014 Habit Tracker & Daily Planner")
        self.setWindowIcon(icons.app_icon())
        self.resize(1340, 880)
        self.setMinimumSize(1080, 700)

        self._toasts: list[Toast] = []
        self._current_index = 0

        root = QWidget()
        root.setObjectName("Root")
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.sidebar = Sidebar(self.ctx)
        self.sidebar.navigate.connect(self.navigate_to)
        self.sidebar.toggle_theme.connect(self.toggle_theme)
        layout.addWidget(self.sidebar)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)
        right_layout.addWidget(self._build_topbar())

        self.stack = QStackedWidget()
        right_layout.addWidget(self.stack, 1)
        layout.addWidget(right, 1)

        self.ctx.navigate.connect(self.navigate_to)
        self.ctx.appearance_changed.connect(self.apply_appearance)
        self.ctx.restore_requested.connect(self.restore_database)
        self.ctx.toast.connect(self.show_toast)
        self.ctx.badges_earned.connect(self._on_badges)

        self._build_pages()
        self._setup_tray()

        self.reminders = ReminderService(self.ctx.db)
        self.reminders.start()

        self._clock_timer = QTimer(self)
        self._clock_timer.setInterval(30_000)
        self._clock_timer.timeout.connect(self._tick)
        self._clock_timer.start()

        QApplication.instance().setStyleSheet(
            build_stylesheet(self.ctx.theme, self.ctx.accent))
        self._tick()

    # ------------------------------------------------------------------ UI
    def _build_topbar(self) -> QWidget:
        t = tokens(self.ctx.theme, self.ctx.accent)
        bar = QWidget()
        bar.setFixedHeight(64)
        bar.setStyleSheet(f"background: {t.bg}; border-bottom: 1px solid {t.border};")
        row = QHBoxLayout(bar)
        row.setContentsMargins(28, 10, 24, 10)
        row.setSpacing(10)

        self.clock_label = QLabel()
        self.clock_label.setObjectName("Muted")
        row.addWidget(self.clock_label)
        row.addStretch(1)

        self.streak_chip = QLabel()
        self.streak_chip.setObjectName("WarnPill")
        row.addWidget(self.streak_chip)

        add = primary_button("Quick add", "plus")
        add.setCursor(Qt.CursorShape.PointingHandCursor)
        menu = QMenu(self)
        menu.addAction(icons.icon("check-square", t.text, 16), "New habit", self._quick_habit)
        menu.addAction(icons.icon("list", t.text, 16), "New task", self._quick_task)
        menu.addAction(icons.icon("target", t.text, 16), "New goal", self._quick_goal)
        menu.addAction(icons.icon("bell", t.text, 16), "New reminder", self._quick_reminder)
        menu.addSeparator()
        menu.addAction(icons.icon("note", t.text, 16), "Today's note",
                       lambda: self.navigate_to(7))
        add.setMenu(menu)
        row.addWidget(add)
        self.topbar = bar
        return bar

    def _build_pages(self) -> None:
        while self.stack.count():
            widget = self.stack.widget(0)
            self.stack.removeWidget(widget)
            widget.deleteLater()
        for cls in PAGE_CLASSES:
            page = cls(self.ctx)
            self.stack.addWidget(page)
        self.stack.setCurrentIndex(self._current_index)
        # re-apply the current page's header actions are page-local, no work here

    def _setup_tray(self) -> None:
        self.tray = QSystemTrayIcon(icons.app_icon(), self)
        self.tray.setToolTip(f"{APP_NAME} \u00b7 habit tracker")
        menu = QMenu()
        menu.addAction(icons.icon("home", "#eef2fb", 16), "Open Momentum",
                       self.show_window)
        menu.addAction(icons.icon("sun", "#eef2fb", 16), "Today's summary",
                       self._tray_summary)
        menu.addSeparator()
        menu.addAction(icons.icon("x", "#ef4444", 16), "Quit", self._quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._tray_activated)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()
        notifier.attach(self.tray)

    # ------------------------------------------------------------ navigation
    def navigate_to(self, index: int) -> None:
        if not (0 <= index < self.stack.count()):
            return
        self._current_index = index
        self.stack.setCurrentIndex(index)
        self.sidebar.select(index, silent=True)
        page = self.stack.currentWidget()
        if hasattr(page, "refresh"):
            page.refresh()

    def toggle_theme(self) -> None:
        self.ctx.set_theme("light" if self.ctx.theme == "dark" else "dark")
        self.apply_appearance()

    def apply_appearance(self) -> None:
        icons.clear_cache()
        app = QApplication.instance()
        app.setStyleSheet(build_stylesheet(self.ctx.theme, self.ctx.accent))
        self.sidebar.refresh_theme()
        self._restyle_topbar()
        QTimer.singleShot(10, self._rebuild_everything)

    def _rebuild_everything(self) -> None:
        self._build_pages()
        self._tick()

    def _restyle_topbar(self) -> None:
        t = tokens(self.ctx.theme, self.ctx.accent)
        for widget in self.topbar.findChildren(*[QLabel]):
            if widget.objectName() == "WarnPill":
                continue
            widget.setStyleSheet(f"color: {t.muted};")
        self.topbar.setStyleSheet(
            f"background: {t.bg}; border-bottom: 1px solid {t.border};")
        self.streak_chip.setStyleSheet("")
        self.streak_chip.setObjectName("WarnPill")

    def _tick(self) -> None:
        now = datetime.now()
        self.clock_label.setText(
            f"{WEEKDAYS_FULL[now.weekday()]}, {MONTHS[now.month - 1]} "
            f"{now.day} \u00b7 {now.strftime('%H:%M')}")
        streak = perfect_day_streak(self.ctx.db)
        self.streak_chip.setText(f"\U0001f525 {streak} day streak")
        self.streak_chip.setToolTip("Consecutive days with every habit completed")

    # --------------------------------------------------------------- toasts
    def show_toast(self, title: str, body: str) -> None:
        toast = Toast(title, body, self, accent=self.ctx.accent)
        toast.setParent(self)
        self._toasts.append(toast)
        toast.destroyed.connect(
            lambda: self._toasts.remove(toast) if toast in self._toasts else None)
        # show first: _position_toasts() only lays out toasts that are visible,
        # otherwise a new toast stays at (0, 0) in the top-left corner.
        toast.show()
        self._position_toasts()
        toast.raise_()

    def _position_toasts(self) -> None:
        margin = 22
        y = self.height() - margin
        for toast in reversed(self._toasts):
            if not toast.isVisible():
                continue
            toast.adjustSize()
            h = max(toast.sizeHint().height(), 58)
            y -= h
            x = max(margin, self.width() - toast.width() - margin)
            toast.move(QPoint(x, max(margin, y)))
            y -= 10

    def resizeEvent(self, event):  # noqa: N802
        super().resizeEvent(event)
        self._position_toasts()

    def _on_badges(self, badges) -> None:
        for badge in badges:
            self.show_toast(f"Badge unlocked \u00b7 {badge['title']}",
                            badge["description"])

    # ---------------------------------------------------------------- tray
    def _tray_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.ActivationReason.Trigger,
                      QSystemTrayIcon.ActivationReason.DoubleClick):
            self.show_window()

    def _tray_summary(self) -> None:
        db = self.ctx.db
        day = date.today().isoformat()
        db.refresh_daily_stats(day)
        stats = db.stats_for(day)
        if stats:
            body = (f"{stats['habits_done']}/{stats['habits_total']} habits, "
                    f"{stats['tasks_done']}/{stats['tasks_total']} tasks, "
                    f"{stats['productivity']:.0f}% productivity")
        else:
            body = "No activity logged yet today."
        notifier.show("Today at a glance", body, force=True)

    def show_window(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _quit(self) -> None:
        self.reminders.stop()
        self.ctx.db.close()
        QApplication.instance().quit()

    # --------------------------------------------------------------- events
    def closeEvent(self, event):  # noqa: N802
        if self.ctx.db.get_bool("close_to_tray", True) and self.tray.isVisible():
            event.ignore()
            self.hide()
            if not self.ctx.db.get_setting("tray_hint_shown", ""):
                self.ctx.db.set_setting("tray_hint_shown", "1")
                notifier.show("Momentum is still running",
                              "Reminders keep working. Reopen from the tray icon.",
                              force=True)
            return
        self.reminders.stop()
        self.ctx.db.close()
        super().closeEvent(event)

    # -------------------------------------------------------------- restore
    def restore_database(self, path: str) -> None:
        try:
            self.reminders.stop()
            self.ctx.db.close()
            backup_service.restore_backup(path)
            new_db = Database()
            for habit in new_db.habits():
                new_db.recalc_streak(habit["id"])
            new_db.refresh_daily_stats()
            self.ctx.db = new_db
            self.reminders = ReminderService(new_db)
            self.reminders.start()
            self.ctx.theme = new_db.get_setting("theme", "dark") or "dark"
            self.ctx.accent = new_db.get_setting("accent", "#6c8cff") or "#6c8cff"
            QApplication.instance().setStyleSheet(
                build_stylesheet(self.ctx.theme, self.ctx.accent))
            self.sidebar.ctx = self.ctx
            self.sidebar.refresh_theme()
            self._build_pages()
            self.show_toast("Backup restored", "Your data has been restored.")
        except Exception as exc:
            log.exception("Restore failed")
            self.show_toast("Restore failed", str(exc))

    # ------------------------------------------------------------ quick add
    def _quick_habit(self) -> None:
        if HabitDialog(self.ctx, parent=self).exec():
            self.ctx.refresh()

    def _quick_task(self) -> None:
        if TaskDialog(self.ctx, parent=self).exec():
            self.ctx.refresh()

    def _quick_goal(self) -> None:
        if GoalDialog(self.ctx, parent=self).exec():
            self.ctx.refresh()

    def _quick_reminder(self) -> None:
        if ReminderDialog(self.ctx, parent=self).exec():
            self.ctx.refresh()

    def show_minimized(self) -> None:
        self.hide()
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()
