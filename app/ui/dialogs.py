"""Modal dialogs for creating and editing every kind of record."""
from __future__ import annotations

import re
from datetime import date

from PySide6.QtCore import QDate, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (QCheckBox, QComboBox, QCompleter, QDateEdit,
                               QDialog, QFrame, QGridLayout, QHBoxLayout,
                               QInputDialog, QLabel, QLineEdit, QMessageBox,
                               QPlainTextEdit, QPushButton, QScrollArea,
                               QSizePolicy, QSpinBox, QVBoxLayout, QWidget)

from ..config import ACCENTS, PERIODS, PRIORITIES, WEEKDAYS, today
from . import icons
from .theme import hex_to_rgba, tokens
from .widgets import Label, Pill, icon_button, primary_button

TIME_RE = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")
ICON_NAMES = ["spark", "flame", "water", "book", "code", "shield", "exercise",
              "meditate", "nophone", "clock", "sun", "moon", "target", "star",
              "heart", "bolt", "trophy", "note", "check", "crown"]


def valid_time(text: str) -> bool:
    text = (text or "").strip()
    return text == "" or bool(TIME_RE.match(text))


# ----------------------------------------------------------------- helpers
def confirm(parent: QWidget, title: str, text: str, ok_text: str = "Delete") -> bool:
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(text)
    box.setIcon(QMessageBox.Icon.Warning)
    box.setStandardButtons(QMessageBox.StandardButton.Cancel)
    ok = box.addButton(ok_text, QMessageBox.ButtonRole.DestructiveRole)
    box.setDefaultButton(QMessageBox.StandardButton.Cancel)
    box.exec()
    return box.clickedButton() is ok


def ask_text(parent: QWidget, title: str, label: str, default: str = "") -> str | None:
    text, ok = QInputDialog.getText(parent, title, label, QLineEdit.EchoMode.Normal,
                                    default)
    return text.strip() if ok and text.strip() else None


class ColorPicker(QWidget):
    changed = Signal(str)

    def __init__(self, current: str = "#6c8cff", parent=None):
        super().__init__(parent)
        self.value = current or "#6c8cff"
        self._buttons: list[QPushButton] = []
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(7)
        for color in ACCENTS:
            btn = QPushButton()
            btn.setFixedSize(24, 24)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setToolTip(color)
            btn.clicked.connect(lambda _=False, c=color: self.set_value(c))
            lay.addWidget(btn)
            self._buttons.append(btn)
        lay.addStretch(1)
        self._refresh()

    def set_value(self, color: str) -> None:
        self.value = color
        self._refresh()
        self.changed.emit(color)

    def _refresh(self) -> None:
        for btn, color in zip(self._buttons, ACCENTS):
            selected = color.lower() == self.value.lower()
            border = "2px solid #ffffff" if selected else "1px solid transparent"
            btn.setStyleSheet(
                f"QPushButton {{ background: {color}; border-radius: 12px;"
                f" border: {border}; }}"
                f"QPushButton:hover {{ border: 2px solid #ffffff; }}")


class WeekdayPicker(QWidget):
    def __init__(self, selected: str = "1,2,3,4,5", parent=None):
        super().__init__(parent)
        chosen = {int(x) for x in selected.split(",") if x.strip().isdigit()}
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        self.checks: list[QCheckBox] = []
        for i, name in enumerate(WEEKDAYS, start=1):
            cb = QCheckBox(name)
            cb.setChecked(i in chosen)
            lay.addWidget(cb)
            self.checks.append(cb)
        lay.addStretch(1)

    def value(self) -> str:
        days = [str(i) for i, cb in enumerate(self.checks, start=1) if cb.isChecked()]
        return ",".join(days)


class FormDialog(QDialog):
    """Base dialog: header, scrollable body and footer buttons."""

    def __init__(self, ctx, title: str, subtitle: str = "", width: int = 560,
                 save_text: str = "Save", parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.setObjectName("Modal")
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(width)
        self._t = tokens(ctx.theme, ctx.accent)
        self.setStyleSheet(f"QDialog#Modal {{ background: {self._t.bg}; }}")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        header = QFrame()
        header.setObjectName("DialogHeader")
        hl = QHBoxLayout(header)
        hl.setContentsMargins(22, 16, 16, 14)
        hl.setSpacing(10)
        col = QVBoxLayout()
        col.setSpacing(2)
        col.addWidget(Label(title, "DialogTitle"))
        if subtitle:
            col.addWidget(Label(subtitle, "Faint", wrap=True))
        hl.addLayout(col, 1)
        close = icon_button("x", self._t.muted, "Close", 14)
        close.clicked.connect(self.reject)
        hl.addWidget(close, 0, Qt.AlignmentFlag.AlignTop)
        outer.addWidget(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        body = QWidget()
        self.form = QVBoxLayout(body)
        self.form.setContentsMargins(22, 18, 22, 18)
        self.form.setSpacing(14)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)

        footer = QFrame()
        footer.setObjectName("DialogFooter")
        fl = QHBoxLayout(footer)
        fl.setContentsMargins(22, 12, 22, 14)
        fl.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel.clicked.connect(self.reject)
        fl.addWidget(cancel)
        self.save_btn = primary_button(save_text, "check")
        # self.accept() dispatches to the dialog subclass, which validates and
        # writes the record before closing.
        self.save_btn.clicked.connect(self.accept)
        fl.addWidget(self.save_btn)
        outer.addWidget(footer)
        self.adjustSize()

    # ------------------------------------------------------------ form API
    def add_field(self, label: str, widget: QWidget, hint: str = "") -> QWidget:
        box = QVBoxLayout()
        box.setSpacing(5)
        box.addWidget(Label(label, "Faint"))
        box.addWidget(widget)
        if hint:
            box.addWidget(Label(hint, "Faint", wrap=True))
        self.form.addLayout(box)
        return widget

    def add_row(self, left: tuple[str, QWidget], right: tuple[str, QWidget]) -> None:
        row = QHBoxLayout()
        row.setSpacing(12)
        for label, widget in (left, right):
            box = QVBoxLayout()
            box.setSpacing(5)
            box.addWidget(Label(label, "Faint"))
            box.addWidget(widget)
            row.addLayout(box, 1)
        self.form.addLayout(row)

    def add_widget(self, widget: QWidget) -> QWidget:
        self.form.addWidget(widget)
        return widget

    def _try_accept(self) -> None:
        # Kept for callers that used it; must dispatch to the subclass so the
        # record is actually saved.
        self.accept()

    def validate(self) -> bool:  # overridden
        return True

    def warn(self, message: str) -> None:
        box = QMessageBox(self)
        box.setWindowTitle("Check your input")
        box.setText(message)
        box.setIcon(QMessageBox.Icon.Information)
        box.exec()


def _line(placeholder: str = "", text: str = "") -> QLineEdit:
    edit = QLineEdit(text)
    edit.setPlaceholderText(placeholder)
    return edit


def _text(height: int = 70, text: str = "", placeholder: str = "") -> QPlainTextEdit:
    box = QPlainTextEdit(text)
    box.setPlaceholderText(placeholder)
    box.setFixedHeight(height)
    return box


def _date_edit(value: str | None) -> QDateEdit:
    edit = QDateEdit()
    edit.setCalendarPopup(True)
    edit.setDisplayFormat("dd MMM yyyy")
    if value:
        try:
            edit.setDate(QDate.fromString(value, "yyyy-MM-dd"))
        except Exception:
            edit.setDate(QDate.currentDate())
    else:
        edit.setDate(QDate.currentDate())
    return edit


# ----------------------------------------------------------------- habit
class HabitDialog(FormDialog):
    def __init__(self, ctx, habit: dict | None = None, parent=None):
        super().__init__(ctx, "Edit habit" if habit else "New habit",
                         "Small daily actions become remarkable results.",
                         parent=parent, save_text="Save habit")
        self.habit = dict(habit) if habit else {}
        db = ctx.db
        self.name = _line("e.g. Read 20 pages", self.habit.get("name", ""))
        self.add_field("Habit name", self.name)
        self.description = _text(64, self.habit.get("description", ""),
                                 "Why does this habit matter?")
        self.add_field("Description", self.description)

        cat_row = QWidget()
        crl = QHBoxLayout(cat_row)
        crl.setContentsMargins(0, 0, 0, 0)
        crl.setSpacing(6)
        self.category = QComboBox()
        self.category.addItem("Uncategorised", None)
        for cat in db.categories("habit"):
            self.category.addItem(cat["name"], cat["id"])
        if self.habit.get("category_id"):
            idx = self.category.findData(self.habit["category_id"])
            if idx >= 0:
                self.category.setCurrentIndex(idx)
        crl.addWidget(self.category, 1)
        add_cat = icon_button("plus", ctx.accent, "New category", 14)
        add_cat.clicked.connect(self._new_category)
        crl.addWidget(add_cat)
        self.add_field("Category", cat_row)
        self._crl = crl

        self.color = ColorPicker(self.habit.get("color", ctx.accent))
        self.icon_combo = QComboBox()
        for name in ICON_NAMES:
            self.icon_combo.addItem(icons.icon(name, ctx.accent, 16), name.capitalize(), name)
        if self.habit.get("icon"):
            idx = self.icon_combo.findData(self.habit["icon"])
            if idx >= 0:
                self.icon_combo.setCurrentIndex(idx)
        self.add_row(("Colour", self.color), ("Icon", self.icon_combo))

        self.schedule = QComboBox()
        self.schedule.addItem("Every day", "daily")
        self.schedule.addItem("Weekly (specific days)", "weekly")
        self.schedule.addItem("Custom (every N days)", "custom")
        idx = self.schedule.findData(self.habit.get("schedule_type", "daily"))
        self.schedule.setCurrentIndex(max(0, idx))
        self.add_field("Schedule", self.schedule)

        self.weekdays = WeekdayPicker(self.habit.get("schedule_days", "1,2,3,4,5"))
        self.weekday_box = self.add_field("Repeat on", self.weekdays)

        self.interval = QSpinBox()
        self.interval.setRange(2, 90)
        self.interval.setValue(int(self.habit.get("interval_days", 2) or 2))
        self.anchor = _date_edit(self.habit.get("anchor_date") or today().isoformat())
        self.interval_row = QWidget()
        irl = QHBoxLayout(self.interval_row)
        irl.setContentsMargins(0, 0, 0, 0)
        irl.setSpacing(10)
        irl.addWidget(self.interval)
        irl.addWidget(Label("days, starting", "Muted"))
        irl.addWidget(self.anchor, 1)
        self.add_field("Custom interval", self.interval_row)

        self.target = QSpinBox()
        self.target.setRange(1, 999)
        self.target.setValue(int(self.habit.get("target_value", 1) or 1))
        self.unit = _line("times, minutes, pages, litres",
                          self.habit.get("target_unit", "times"))
        self.add_row(("Daily target", self.target), ("Unit", self.unit))

        self.reminder = _line("HH:MM (optional)", self.habit.get("reminder_time", ""))
        self.add_field("Reminder time", self.reminder,
                       "A Windows notification reminds you if this habit is still open.")

        self.goal = QComboBox()
        self.goal.addItem("No goal", None)
        for g in db.goals():
            if g["status"] == "active":
                self.goal.addItem(g["title"], g["id"])
        if self.habit.get("goal_id"):
            gi = self.goal.findData(self.habit["goal_id"])
            if gi >= 0:
                self.goal.setCurrentIndex(gi)
        self.add_field("Link to goal", self.goal)

        self.status = QComboBox()
        self.status.addItem("Active", "active")
        self.status.addItem("Paused", "paused")
        si = self.status.findData(self.habit.get("status", "active"))
        self.status.setCurrentIndex(max(0, si))
        self.add_field("Status", self.status)

        self.schedule.currentIndexChanged.connect(self._sync_schedule)
        self._sync_schedule()

    def _new_category(self) -> None:
        name = ask_text(self, "New category", "Category name")
        if not name:
            return
        cat_id = self.ctx.db.add_category(name, self.ctx.accent, "habit")
        self.category.addItem(name, cat_id)
        self.category.setCurrentIndex(self.category.count() - 1)

    def _sync_schedule(self) -> None:
        kind = self.schedule.currentData()
        self.weekday_box.setVisible(kind == "weekly")
        self.interval_row.setVisible(kind == "custom")

    def validate(self) -> bool:
        if not self.name.text().strip():
            self.warn("Please enter a habit name.")
            return False
        if not valid_time(self.reminder.text()):
            self.warn("Reminder time must be in 24-hour HH:MM format, or empty.")
            return False
        if self.schedule.currentData() == "weekly" and not self.weekdays.value():
            self.warn("Select at least one weekday for a weekly habit.")
            return False
        return True

    def values(self) -> dict:
        return {
            "name": self.name.text().strip(),
            "description": self.description.toPlainText().strip(),
            "category_id": self.category.currentData(),
            "color": self.color.value,
            "icon": self.icon_combo.currentData(),
            "schedule_type": self.schedule.currentData(),
            "schedule_days": self.weekdays.value() or "1,2,3,4,5,6,7",
            "interval_days": self.interval.value(),
            "anchor_date": self.anchor.date().toString("yyyy-MM-dd"),
            "target_value": self.target.value(),
            "target_unit": self.unit.text().strip() or "times",
            "reminder_time": self.reminder.text().strip(),
            "goal_id": self.goal.currentData(),
            "status": self.status.currentData(),
        }

    def accept(self) -> None:
        if not self.validate():
            return
        data = self.values()
        if self.habit.get("id"):
            self.ctx.db.update_habit(self.habit["id"], data)
        else:
            self.ctx.db.add_habit(data)
        self.ctx.refresh()
        self.ctx.celebrate()
        super().accept()


# ------------------------------------------------------------------ task
class TaskDialog(FormDialog):
    def __init__(self, ctx, task: dict | None = None, parent=None):
        super().__init__(ctx, "Edit task" if task else "New task",
                         "Capture it now, finish it when it is time.",
                         parent=parent, save_text="Save task")
        self.task = dict(task) if task else {}
        db = ctx.db
        self.title_edit = _line("What needs to be done?",
                                self.task.get("title", ""))
        self.add_field("Task", self.title_edit)
        self.description = _text(64, self.task.get("description", ""),
                                 "Add context, links or acceptance criteria")
        self.add_field("Description", self.description)

        cat_row = QWidget()
        crl = QHBoxLayout(cat_row)
        crl.setContentsMargins(0, 0, 0, 0)
        crl.setSpacing(6)
        self.category = QComboBox()
        self.category.addItem("Uncategorised", None)
        for cat in db.categories("task"):
            self.category.addItem(cat["name"], cat["id"])
        if self.task.get("category_id"):
            idx = self.category.findData(self.task["category_id"])
            if idx >= 0:
                self.category.setCurrentIndex(idx)
        crl.addWidget(self.category, 1)
        add_cat = icon_button("plus", ctx.accent, "New category", 14)
        add_cat.clicked.connect(self._new_category)
        crl.addWidget(add_cat)
        self.add_field("Category", cat_row)

        self.priority = QComboBox()
        for p in PRIORITIES:
            self.priority.addItem(p, p)
        pi = self.priority.findData(self.task.get("priority", "Medium"))
        self.priority.setCurrentIndex(max(0, pi))

        self.recurring = QComboBox()
        for label, key in (("Does not repeat", "none"), ("Every day", "daily"),
                           ("Weekdays", "weekdays"), ("Every week", "weekly"),
                           ("Every month", "monthly")):
            self.recurring.addItem(label, key)
        ri = self.recurring.findData(self.task.get("recurring", "none"))
        self.recurring.setCurrentIndex(max(0, ri))
        self.add_row(("Priority", self.priority), ("Repeats", self.recurring))

        self.has_due = QCheckBox("Set a deadline")
        self.has_due.setChecked(bool(self.task.get("due_date")))
        self.due_date = _date_edit(self.task.get("due_date"))
        self.due_time = _line("HH:MM (optional)", self.task.get("due_time", ""))
        due_row = QWidget()
        drl = QHBoxLayout(due_row)
        drl.setContentsMargins(0, 0, 0, 0)
        drl.setSpacing(10)
        drl.addWidget(self.due_date, 1)
        drl.addWidget(self.due_time, 1)
        self.add_field("Deadline", due_row)
        self.add_widget(self.has_due)
        self.has_due.toggled.connect(self._sync_due)
        self._sync_due(self.has_due.isChecked())

        self.goal = QComboBox()
        self.goal.addItem("No goal", None)
        for g in db.goals():
            if g["status"] == "active":
                self.goal.addItem(g["title"], g["id"])
        if self.task.get("goal_id"):
            gi = self.goal.findData(self.task["goal_id"])
            if gi >= 0:
                self.goal.setCurrentIndex(gi)
        self.add_field("Link to goal", self.goal)

        existing = ""
        if self.task.get("id"):
            existing = "\n".join(s["title"] for s in db.subtasks(self.task["id"]))
        self.subtasks = _text(84, existing, "One subtask per line")
        self.add_field("Subtasks", self.subtasks,
                       "Each line becomes a checkable subtask.")

    def _new_category(self) -> None:
        name = ask_text(self, "New category", "Category name")
        if not name:
            return
        cat_id = self.ctx.db.add_category(name, self.ctx.accent, "task")
        self.category.addItem(name, cat_id)
        self.category.setCurrentIndex(self.category.count() - 1)

    def _sync_due(self, enabled: bool) -> None:
        self.due_date.setEnabled(enabled)
        self.due_time.setEnabled(enabled)

    def validate(self) -> bool:
        if not self.title_edit.text().strip():
            self.warn("Please enter a task title.")
            return False
        if self.has_due.isChecked() and not valid_time(self.due_time.text()):
            self.warn("Deadline time must be HH:MM, or empty.")
            return False
        return True

    def accept(self) -> None:
        if not self.validate():
            return
        db = self.ctx.db
        data = {
            "title": self.title_edit.text().strip(),
            "description": self.description.toPlainText().strip(),
            "category_id": self.category.currentData(),
            "priority": self.priority.currentData(),
            "recurring": self.recurring.currentData(),
            "goal_id": self.goal.currentData(),
            "due_date": (self.due_date.date().toString("yyyy-MM-dd")
                         if self.has_due.isChecked() else ""),
            "due_time": (self.due_time.text().strip()
                         if self.has_due.isChecked() else ""),
        }
        subtasks = [s.strip() for s in self.subtasks.toPlainText().splitlines()
                    if s.strip()]
        if self.task.get("id"):
            tid = self.task["id"]
            db.update_task(tid, data)
            db.execute("DELETE FROM subtasks WHERE task_id = ?", (tid,))
            for i, title in enumerate(subtasks):
                db.execute("INSERT INTO subtasks(task_id, title, sort_order) "
                           "VALUES (?, ?, ?)", (tid, title, i))
        else:
            db.add_task(data, subtasks)
        self.ctx.refresh()
        super().accept()


# ------------------------------------------------------------------ goal
class GoalDialog(FormDialog):
    def __init__(self, ctx, goal: dict | None = None, parent=None):
        super().__init__(ctx, "Edit goal" if goal else "New goal",
                         "Turn an intention into a measurable target.",
                         parent=parent, save_text="Save goal")
        self.goal = goal or {}
        db = ctx.db
        self.title_edit = _line("e.g. Read 12 books", self.goal.get("title", ""))
        self.add_field("Goal", self.title_edit)
        self.description = _text(60, self.goal.get("description", ""),
                                 "What does success look like?")
        self.add_field("Description", self.description)
        self.category = _line("e.g. Learning, Health, Career",
                              self.goal.get("category", ""))
        self.add_field("Category", self.category)

        self.target = QSpinBox()
        self.target.setRange(1, 100000)
        self.target.setValue(int(self.goal.get("target_value", 12) or 12))
        self.unit = QComboBox()
        self.unit.setEditable(True)
        for u in ("%", "sessions", "books", "hours", "pages", "days"):
            self.unit.addItem(u)
        current_unit = self.goal.get("unit", "%")
        idx = self.unit.findText(current_unit)
        if idx >= 0:
            self.unit.setCurrentIndex(idx)
        else:
            self.unit.setEditText(current_unit)
        self.add_row(("Target value", self.target), ("Unit", self.unit))

        self.current = QSpinBox()
        self.current.setRange(0, 100000)
        self.current.setValue(int(self.goal.get("current_value", 0) or 0))
        self.target_date = _date_edit(self.goal.get("target_date"))
        self.add_row(("Manual progress", self.current), ("Target date", self.target_date))
        self.add_widget(Label(
            "Linked habits can drive progress automatically. "
            "Use the unit 'sessions' to count habit completions.",
            "Faint", wrap=True))

        self.color = ColorPicker(self.goal.get("color") or self.ctx.accent)
        self.add_field("Colour", self.color)

        linked = {h["id"] for h in db.goal_habits(self.goal["id"])} if self.goal.get("id") else set()
        self.habit_checks: list[tuple[int, QCheckBox]] = []
        holder = QWidget()
        hl = QVBoxLayout(holder)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(4)
        for h in db.habits():
            cb = QCheckBox(h["name"])
            cb.setChecked(h["id"] in linked)
            hl.addWidget(cb)
            self.habit_checks.append((h["id"], cb))
        if not self.habit_checks:
            hl.addWidget(Label("No habits yet", "Faint"))
        self.add_field("Connected habits", holder)

    def validate(self) -> bool:
        if not self.title_edit.text().strip():
            self.warn("Please enter a goal title.")
            return False
        return True

    def accept(self) -> None:
        if not self.validate():
            return
        db = self.ctx.db
        data = {
            "title": self.title_edit.text().strip(),
            "description": self.description.toPlainText().strip(),
            "category": self.category.text().strip(),
            "target_value": self.target.value(),
            "current_value": self.current.value(),
            "unit": self.unit.currentText().strip() or "%",
            "target_date": self.target_date.date().toString("yyyy-MM-dd"),
            "color": self.color.value,
        }
        checked = [hid for hid, cb in self.habit_checks if cb.isChecked()]
        if self.goal.get("id"):
            gid = self.goal["id"]
            db.update_goal(gid, data)
            current = {h["id"] for h in db.goal_habits(gid)}
            for hid in checked:
                if hid not in current:
                    db.link_goal_habit(gid, hid)
            for hid in current - set(checked):
                db.unlink_goal_habit(gid, hid)
        else:
            db.add_goal(data, checked)
        self.ctx.refresh()
        self.ctx.celebrate()
        super().accept()


# -------------------------------------------------------------- reminder
class ReminderDialog(FormDialog):
    def __init__(self, ctx, reminder: dict | None = None, parent=None):
        super().__init__(ctx, "Edit reminder" if reminder else "New reminder",
                         "Windows will notify you even when Momentum is minimised.",
                         parent=parent, save_text="Save reminder")
        self.reminder = reminder or {}
        self.title_edit = _line("e.g. Review the day", self.reminder.get("title", ""))
        self.add_field("Title", self.title_edit)
        self.message = _line("Optional details", self.reminder.get("message", ""))
        self.add_field("Message", self.message)
        self.time = _line("HH:MM", self.reminder.get("time", "09:00"))
        self.repeat = QComboBox()
        for label, key in (("Every day", "daily"), ("Weekdays", "weekdays"),
                           ("Weekly", "weekly"), ("Once (today)", "once")):
            self.repeat.addItem(label, key)
        ri = self.repeat.findData(self.reminder.get("repeat", "daily"))
        self.repeat.setCurrentIndex(max(0, ri))
        self.add_row(("Time", self.time), ("Repeats", self.repeat))
        self.weekday = QComboBox()
        for i, name in enumerate(WEEKDAYS, start=1):
            self.weekday.addItem(name, i)
        wi = self.weekday.findData(self.reminder.get("weekday", 1))
        self.weekday.setCurrentIndex(max(0, wi))
        self.add_field("Weekly day", self.weekday)
        self.repeat.currentIndexChanged.connect(
            lambda: self.weekday.setEnabled(self.repeat.currentData() == "weekly"))
        self.enabled = QCheckBox("Reminder enabled")
        self.enabled.setChecked(bool(self.reminder.get("enabled", 1)))
        self.add_widget(self.enabled)

    def validate(self) -> bool:
        if not self.title_edit.text().strip():
            self.warn("Please enter a reminder title.")
            return False
        if not TIME_RE.match((self.time.text() or "").strip()):
            self.warn("Enter the reminder time as HH:MM (24-hour).")
            return False
        return True

    def accept(self) -> None:
        if not self.validate():
            return
        data = {
            "title": self.title_edit.text().strip(),
            "message": self.message.text().strip(),
            "time": self.time.text().strip(),
            "repeat": self.repeat.currentData(),
            "weekday": self.weekday.currentData(),
            "enabled": 1 if self.enabled.isChecked() else 0,
        }
        if self.reminder.get("id"):
            self.ctx.db.update_reminder(self.reminder["id"], data)
        else:
            self.ctx.db.add_reminder(data)
        self.ctx.refresh()
        super().accept()


# --------------------------------------------------------------- routine
class RoutineItemDialog(FormDialog):
    def __init__(self, ctx, routine_id: int, item: dict | None = None, parent=None):
        super().__init__(ctx, "Edit activity" if item else "Add activity",
                         "Routine activities can remind you at a set time.",
                         width=460, parent=parent, save_text="Save")
        self.item = item or {}
        self.routine_id = routine_id
        self.title_edit = _line("e.g. Stretch for 5 minutes",
                                self.item.get("title", ""))
        self.add_field("Activity", self.title_edit)
        self.time = _line("HH:MM (optional)", self.item.get("reminder_time", ""))
        self.add_field("Reminder time", self.time)

    def validate(self) -> bool:
        if not self.title_edit.text().strip():
            self.warn("Please enter the activity name.")
            return False
        if not valid_time(self.time.text()):
            self.warn("Reminder time must be HH:MM, or empty.")
            return False
        return True

    def accept(self) -> None:
        if not self.validate():
            return
        if self.item.get("id"):
            self.ctx.db.update_routine_item(self.item["id"],
                                            self.title_edit.text().strip(),
                                            self.time.text().strip())
        else:
            self.ctx.db.add_routine_item(self.routine_id,
                                         self.title_edit.text().strip(),
                                         self.time.text().strip())
        self.ctx.refresh()
        super().accept()


class RoutineDialog(FormDialog):
    def __init__(self, ctx, routine: dict, parent=None):
        super().__init__(ctx, "Edit routine", "Name it and set the reminder time.",
                         width=460, parent=parent, save_text="Save")
        self.routine = routine
        self.name = _line("Routine name", routine["name"])
        self.add_field("Name", self.name)
        self.time = _line("HH:MM", routine["reminder_time"] or "")
        self.add_field("Reminder time", self.time)

    def validate(self) -> bool:
        if not self.name.text().strip():
            self.warn("Please enter a routine name.")
            return False
        if not valid_time(self.time.text()):
            self.warn("Reminder time must be HH:MM, or empty.")
            return False
        return True

    def accept(self) -> None:
        if not self.validate():
            return
        self.ctx.db.update_routine(self.routine["id"], self.name.text().strip(),
                                   self.time.text().strip())
        self.ctx.refresh()
        super().accept()


# ------------------------------------------------------- habit history
class HistoryGrid(QWidget):
    """12-week grid of a single habit's completion status."""

    def __init__(self, ctx, habit: dict, parent=None):
        super().__init__(parent)
        from ..services.streak import is_scheduled

        self.ctx = ctx
        self.habit = habit
        self._is_scheduled = is_scheduled
        self.logs = ctx.db.habit_history(habit["id"])
        self.weeks = 14
        self.cell = 18
        self.gap = 5
        end = today()
        start = end - timedelta_days((self.weeks - 1) * 7 + end.weekday())
        self._start = start
        self.setMinimumHeight(self.cell * 7 + self.gap * 6 + 30)
        self.setMinimumWidth(self.weeks * (self.cell + self.gap) + 40)

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        t = tokens(self.ctx.theme, self.ctx.accent)
        font = QFont(self.font())
        font.setPixelSize(10)
        p.setFont(font)
        p.setPen(QColor(t.faint))
        for i, name in enumerate(["Mon", "", "Wed", "", "Fri", "", "Sun"]):
            if name:
                p.drawText(QRectF(0, 24 + i * (self.cell + self.gap), 30, self.cell),
                           Qt.AlignmentFlag.AlignVCenter, name)
        month_seen = set()
        for col in range(self.weeks):
            for row in range(7):
                d = self._start + timedelta_days(col * 7 + row)
                if d > today():
                    continue
                if row == 0 and d.month not in month_seen:
                    month_seen.add(d.month)
                    p.setPen(QColor(t.faint))
                    p.drawText(QRectF(36 + col * (self.cell + self.gap), 4, 52, 14),
                               d.strftime("%b"))
                status = self.logs.get(d.isoformat(), "")
                if status == "done":
                    color = QColor(self.habit.get("color") or t.accent)
                elif status == "missed":
                    color = QColor(hex_to_rgba(t.danger, 0.6))
                elif self._is_scheduled(self.habit, d):
                    color = QColor(hex_to_rgba(t.text, 0.11))
                else:
                    color = QColor(hex_to_rgba(t.text, 0.04))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(color)
                p.drawRoundedRect(QRectF(36 + col * (self.cell + self.gap),
                                         24 + row * (self.cell + self.gap),
                                         self.cell, self.cell), 4.5, 4.5)


def timedelta_days(n: int):
    from datetime import timedelta
    return timedelta(days=n)


class HabitHistoryDialog(QDialog):
    def __init__(self, ctx, habit: dict, parent=None):
        super().__init__(parent)
        from ..services.streak import consistency, milestone_for

        self.ctx = ctx
        t = tokens(ctx.theme, ctx.accent)
        self.setWindowTitle(f"{habit['name']} \u00b7 history")
        self.setMinimumWidth(540)
        self.setStyleSheet(f"QDialog {{ background: {t.bg}; }}")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 18)
        lay.setSpacing(14)

        head = QHBoxLayout()
        chip = QLabel()
        chip.setFixedSize(38, 38)
        chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
        color = habit.get("color") or ctx.accent
        chip.setStyleSheet(f"background: {hex_to_rgba(color, 0.16)}; border-radius: 12px;")
        chip.setPixmap(icons.icon(habit.get("icon") or "spark", color, 20).pixmap(20, 20))
        head.addWidget(chip)
        col = QVBoxLayout()
        col.setSpacing(1)
        col.addWidget(Label(habit["name"], "DialogTitle"))
        col.addWidget(Label(habit.get("description") or "No description", "Faint"))
        head.addLayout(col, 1)
        lay.addLayout(head)

        stats = ctx.db.streak_row(habit["id"])
        current = int(stats["current_streak"]) if stats else 0
        longest = int(stats["longest_streak"]) if stats else 0
        total = int(stats["total_success"]) if stats else 0
        consistency_pct = consistency(ctx.db, habit, 30)
        grid = QHBoxLayout()
        grid.setSpacing(10)
        for label, value in (("Current", current), ("Longest", longest),
                             ("Completed", total)):
            box = QFrame()
            box.setObjectName("CardFlat")
            bl = QVBoxLayout(box)
            bl.setContentsMargins(12, 10, 12, 10)
            bl.setSpacing(1)
            bl.addWidget(Label(str(value), "H1"))
            bl.addWidget(Label(label, "Faint"))
            grid.addWidget(box, 1)
        box = QFrame()
        box.setObjectName("CardFlat")
        bl = QVBoxLayout(box)
        bl.setContentsMargins(12, 10, 12, 10)
        bl.setSpacing(1)
        bl.addWidget(Label(f"{consistency_pct:.0f}%", "H1"))
        bl.addWidget(Label("30-day consistency", "Faint"))
        grid.addWidget(box, 1)
        lay.addLayout(grid)

        milestone = milestone_for(longest)
        if milestone:
            lay.addWidget(Pill(f"Milestone reached: {milestone} streak", "success"))
        grid_widget = HistoryGrid(ctx, habit)
        lay.addWidget(grid_widget)
        lay.addWidget(Label("Hover a day to see its date \u00b7 click a habit dot "
                            "to change a record", "Faint", wrap=True))
        close = primary_button("Close", "check")
        close.clicked.connect(self.accept)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(close)
        lay.addLayout(row)
