"""Daily, weekly and monthly calendar with habits, tasks and deadlines."""
from __future__ import annotations

from datetime import date, timedelta

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QPushButton,
                               QVBoxLayout, QWidget)

from ...config import MONTHS, WEEKDAYS, pretty_date, today
from ...services.streak import is_scheduled
from ..dialogs import HabitDialog, TaskDialog
from ..theme import hex_to_rgba, tokens
from ..widgets import (Card, EmptyState, HabitRow, Label, TaskRow,
                       ghost_button, primary_button)
from .base import BasePage, clear_layout


class DayCell(QWidget):
    clicked = Signal(str)

    def __init__(self, ctx, day: date, in_month: bool = True, height: int = 92,
                 parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.day = day
        self.in_month = in_month
        self.selected = False
        self.habit_marks: list[str] = []
        self.task_count = 0
        self.overdue = 0
        self.productivity = 0.0
        self.setMinimumHeight(height)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMouseTracking(True)
        self._hover = False
        self.setToolTip(pretty_date(day))

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(90, 88)

    def enterEvent(self, event):  # noqa: N802
        self._hover = True
        self.update()

    def leaveEvent(self, event):  # noqa: N802
        self._hover = False
        self.update()

    def mousePressEvent(self, event):  # noqa: N802
        self.clicked.emit(self.day.isoformat())

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        t = tokens(self.ctx.theme, self.ctx.accent)
        rect = QRectF(2, 2, self.width() - 4, self.height() - 4)
        if self.selected:
            bg = QColor(hex_to_rgba(t.accent, 0.16))
        elif self._hover:
            bg = QColor(t.surface_alt)
        elif self.in_month:
            bg = QColor(t.surface)
        else:
            bg = QColor(hex_to_rgba(t.text, 0.015))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(rect, 11, 11)
        if self.selected:
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QColor(t.accent))
            p.drawRoundedRect(rect.adjusted(0.6, 0.6, -0.6, -0.6), 11, 11)

        num_font = QFont(self.font())
        num_font.setPixelSize(12)
        is_today = self.day == today()
        num_font.setBold(is_today or self.selected)
        p.setFont(num_font)
        text_color = QColor(t.accent if is_today else
                            (t.text if self.in_month else t.faint))
        p.setPen(text_color)
        p.drawText(QRectF(10, 6, 30, 16), Qt.AlignmentFlag.AlignLeft,
                   str(self.day.day))

        if self.task_count:
            badge = QRectF(self.width() - 30, 6, 20, 15)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(hex_to_rgba(t.accent, 0.18)))
            p.drawRoundedRect(badge, 7, 7)
            p.setPen(QColor(t.accent))
            small = QFont(self.font())
            small.setPixelSize(9)
            small.setBold(True)
            p.setFont(small)
            p.drawText(badge, Qt.AlignmentFlag.AlignCenter, str(self.task_count))

        # habit dots
        y = 30
        for i, color in enumerate(self.habit_marks[:4]):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(color))
            p.drawEllipse(QRectF(11 + i * 10, y, 5.5, 5.5))

        if self.productivity > 0:
            bar = QRectF(10, self.height() - 16, self.width() - 20, 4)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(hex_to_rgba(t.text, 0.08)))
            p.drawRoundedRect(bar, 2, 2)
            width = bar.width() * min(1.0, self.productivity / 100)
            p.setBrush(QColor(hex_to_rgba(t.accent, 0.9)))
            p.drawRoundedRect(QRectF(bar.x(), bar.y(), max(width, 2), 4), 2, 2)


class WeekColumn(QWidget):
    clicked = Signal(str)

    def __init__(self, ctx, day: date, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.day = day
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        card = Card(padding=12, spacing=6)
        head = QHBoxLayout()
        head.addWidget(Label(WEEKDAYS[day.weekday()], "Faint"))
        head.addStretch(1)
        if day == today():
            head.addWidget(Label("Today", "Faint"))
        card.body().addLayout(head)
        card.body().addWidget(Label(str(day.day), "H2"))
        logs = ctx.db.logs_for_date(day.isoformat())
        habits = [h for h in ctx.db.habits() if is_scheduled(dict(h), day)]
        if habits:
            for h in habits[:4]:
                status = logs.get(h["id"])
                mark = "\u2713" if status and status["status"] == "done" else "\u25cb"
                color = h["color"] or ctx.accent
                row = QHBoxLayout()
                dot = QLabel(mark)
                dot.setStyleSheet(f"color: {color}; font-size: 12px;")
                row.addWidget(dot)
                row.addWidget(Label(h["name"], "Muted", wrap=False), 1)
                card.body().addLayout(row)
            if len(habits) > 4:
                card.body().addWidget(Label(f"+{len(habits) - 4} habits", "Faint"))
        else:
            card.body().addWidget(Label("Rest day", "Faint"))
        tasks = ctx.db.q(
            "SELECT title, due_time FROM tasks WHERE due_date = ? AND completed = 0 "
            "ORDER BY due_time", (day.isoformat(),))
        if tasks:
            card.body().addWidget(Label(f"{len(tasks)} task(s) due", "Faint"))
            for task in tasks[:2]:
                card.body().addWidget(Label("\u2022 " + task["title"], "Muted"))
        card.body().addStretch(1)
        lay.addWidget(card, 1)
        self._card = card

    def mousePressEvent(self, event):  # noqa: N802
        self.clicked.emit(self.day.isoformat())


class CalendarPage(BasePage):
    def __init__(self, ctx):
        super().__init__(ctx, "Calendar", "See your habits and deadlines at a glance.")
        self.mode = "month"
        self.cursor = today().replace(day=1)
        self.selected = today()
        self.build()

    def refresh(self) -> None:
        self.build()

    # ------------------------------------------------------------------ build
    def build(self) -> None:
        t = tokens(self.ctx.theme, self.ctx.accent)
        clear_layout(self.body)

        # ------------------------------------------------------------ toolbar
        bar = Card(padding=10, spacing=6)
        row = QHBoxLayout()
        row.setSpacing(6)
        prev = ghost_button("", "chevron-left", t.muted)
        prev.setFixedWidth(34)
        prev.clicked.connect(lambda: self._shift(-1))
        nxt = ghost_button("", "chevron-right", t.muted)
        nxt.setFixedWidth(34)
        nxt.clicked.connect(lambda: self._shift(1))
        row.addWidget(prev)
        self.period_label = Label(self._period_text(), "H2")
        row.addWidget(self.period_label)
        row.addWidget(nxt)
        today_btn = ghost_button("Today", None, t.muted)
        today_btn.clicked.connect(self._go_today)
        row.addWidget(today_btn)
        row.addStretch(1)

        for key, label in (("month", "Month"), ("week", "Week"), ("day", "Day")):
            chip = QPushButton(label)
            chip.setProperty("variant", "chip")
            chip.setCheckable(True)
            chip.setChecked(self.mode == key)
            chip.setCursor(Qt.CursorShape.PointingHandCursor)
            chip.clicked.connect(lambda _=False, k=key: self._set_mode(k))
            row.addWidget(chip)

        add_habit = ghost_button("Habit", "plus", t.muted)
        add_habit.clicked.connect(self._new_habit)
        row.addWidget(add_habit)
        add_task = primary_button("Task", "plus")
        add_task.clicked.connect(self._new_task)
        row.addWidget(add_task)
        bar.body().addLayout(row)
        self.body.addWidget(bar)

        if self.mode == "month":
            self._build_month()
        elif self.mode == "week":
            self._build_week()
        self._build_detail()

    def _period_text(self) -> str:
        if self.mode == "month":
            return f"{MONTHS[self.cursor.month - 1]} {self.cursor.year}"
        if self.mode == "week":
            start = self.selected - timedelta(days=self.selected.weekday())
            end = start + timedelta(days=6)
            return (f"{start.day} {MONTHS[start.month - 1][:3]} \u2013 "
                    f"{end.day} {MONTHS[end.month - 1][:3]} {end.year}")
        return pretty_date(self.selected)

    # --------------------------------------------------------------- month
    def _build_month(self) -> None:
        grid_card = Card(padding=12, spacing=6)
        header = QGridLayout()
        header.setSpacing(6)
        for i, name in enumerate(WEEKDAYS):
            lbl = Label(name, "Faint")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            header.addWidget(lbl, 0, i)
        grid_card.body().addLayout(header)

        grid = QGridLayout()
        grid.setSpacing(6)
        first = self.cursor
        start = first - timedelta(days=first.weekday())
        self._cells: list[DayCell] = []
        rows = 6
        month_tasks = self._task_map(start, start + timedelta(days=rows * 7 - 1))
        stats = {r["stat_date"]: float(r["productivity"] or 0)
                 for r in self.db.stats_range(start, start + timedelta(days=rows * 7 - 1))}
        habits = self.db.habits()
        for i in range(rows * 7):
            day = start + timedelta(days=i)
            cell = DayCell(self.ctx, day, in_month=day.month == first.month)
            cell.task_count = month_tasks.get(day.isoformat(), 0)
            cell.productivity = stats.get(day.isoformat(), 0.0)
            cell.habit_marks = self._marks(day, habits)
            cell.selected = day == self.selected
            cell.clicked.connect(self._select_day)
            grid.addWidget(cell, i // 7 + 1, i % 7)
            self._cells.append(cell)
        grid_card.body().addLayout(grid)
        self.body.addWidget(grid_card)

    def _marks(self, day: date, habits) -> list[str]:
        if day > today():
            return []
        logs = self.db.logs_for_date(day.isoformat())
        marks = []
        for h in habits:
            if len(marks) >= 4:
                break
            if not is_scheduled(dict(h), day):
                continue
            row = logs.get(h["id"])
            color = h["color"] or self.ctx.accent
            if row and row["status"] == "done":
                marks.append(color)
            elif row and row["status"] == "missed":
                marks.append(hex_to_rgba("#f04d5e", 0.7))
        return marks

    def _task_map(self, start: date, end: date) -> dict[str, int]:
        rows = self.db.q(
            "SELECT due_date, COUNT(*) AS n FROM tasks WHERE completed = 0 "
            "AND due_date >= ? AND due_date <= ? GROUP BY due_date",
            (start.isoformat(), end.isoformat()))
        return {r["due_date"]: r["n"] for r in rows}

    # ---------------------------------------------------------------- week
    def _build_week(self) -> None:
        start = self.selected - timedelta(days=self.selected.weekday())
        row = QHBoxLayout()
        row.setSpacing(8)
        for i in range(7):
            day = start + timedelta(days=i)
            col = WeekColumn(self.ctx, day)
            col.clicked.connect(self._select_day)
            row.addWidget(col, 1)
        holder = QWidget()
        holder.setLayout(row)
        self.body.addWidget(holder)

    # -------------------------------------------------------------- detail
    def _build_detail(self) -> None:
        t = tokens(self.ctx.theme, self.ctx.accent)
        card = Card(padding=16)
        head = QHBoxLayout()
        head.addWidget(Label(pretty_date(self.selected), "CardTitle"))
        head.addStretch(1)
        if self.selected != today():
            back = ghost_button("Back to today", None, t.muted)
            back.clicked.connect(self._go_today)
            head.addWidget(back)
        card.body().addLayout(head)

        day = self.selected
        habits = [h for h in self.db.habits() if is_scheduled(dict(h), day)]
        logs = self.db.logs_for_date(day.isoformat())
        done = sum(1 for h in habits
                   if logs.get(h["id"]) and logs[h["id"]]["status"] == "done")
        due_tasks = self.db.q(
            "SELECT t.*, c.name AS category_name FROM tasks t "
            "LEFT JOIN categories c ON c.id = t.category_id "
            "WHERE t.due_date = ? ORDER BY t.completed, t.due_time",
            (day.isoformat(),))
        card.body().addWidget(Label(
            f"{done}/{len(habits)} habits complete \u00b7 {len(due_tasks)} tasks due",
            "Muted"))

        if habits:
            for h in habits:
                row = HabitRow(self.ctx, h, day=day)
                row.changed.connect(self.refresh)
                card.body().addWidget(row)
        else:
            card.body().addWidget(Label("No habits scheduled (rest day).", "Faint"))

        if due_tasks:
            card.body().addLayout(_section("Tasks due"))
            for task in due_tasks:
                row = TaskRow(self.ctx, task)
                row.changed.connect(self.refresh)
                card.body().addWidget(row)

        note = self.db.note(day.isoformat())
        if note and note["journal"]:
            card.body().addLayout(_section("Journal"))
            card.body().addWidget(Label(note["journal"][:400], "Muted", wrap=True))
        self.body.addWidget(card)
        self.body.addStretch(1)

    # ------------------------------------------------------------- behaviour
    def _select_day(self, day_iso: str) -> None:
        self.selected = date.fromisoformat(day_iso)
        self.cursor = self.selected.replace(day=1)
        if self.mode == "day":
            self.build()
        else:
            self.build()

    def _set_mode(self, mode: str) -> None:
        self.mode = mode
        if mode == "week":
            self.cursor = self.selected.replace(day=1)
        self.build()

    def _shift(self, direction: int) -> None:
        if self.mode == "month":
            month = self.cursor.month + direction
            year = self.cursor.year
            while month < 1:
                month += 12
                year -= 1
            while month > 12:
                month -= 12
                year += 1
            self.cursor = date(year, month, 1)
        elif self.mode == "week":
            self.selected += timedelta(days=7 * direction)
            self.cursor = self.selected.replace(day=1)
        else:
            self.selected += timedelta(days=direction)
            self.cursor = self.selected.replace(day=1)
        self.build()

    def _go_today(self) -> None:
        self.selected = today()
        self.cursor = today().replace(day=1)
        self.build()

    def _new_habit(self) -> None:
        if HabitDialog(self.ctx, parent=self.window()).exec():
            self.refresh()

    def _new_task(self) -> None:
        if TaskDialog(self.ctx, parent=self.window()).exec():
            self.refresh()


def _section(title: str) -> QHBoxLayout:
    row = QHBoxLayout()
    row.setContentsMargins(0, 8, 0, 0)
    row.addWidget(Label(title, "SectionTitle"))
    row.addStretch(1)
    return row
