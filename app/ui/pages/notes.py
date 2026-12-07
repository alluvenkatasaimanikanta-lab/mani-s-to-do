"""Daily journal, achievements and tomorrow's plans, saved per date."""
from __future__ import annotations

from datetime import date, timedelta

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QListWidget, QListWidgetItem,
                               QPlainTextEdit, QVBoxLayout, QWidget)

from ...config import MONTHS, WEEKDAYS, pretty_date, today
from ..dialogs import confirm
from ..theme import tokens
from ..widgets import (Card, Label, ghost_button, icon_button, primary_button)
from .base import BasePage, clear_layout

MOODS = ["", "\U0001f604 Great", "\U0001f642 Good", "\U0001f610 Okay",
         "\U0001f614 Low", "\U0001f624 Frustrated"]


class NotesPage(BasePage):
    def __init__(self, ctx):
        super().__init__(ctx, "Notes", "Reflect, record wins and plan tomorrow.",
                         scroll=False)
        self.current = today()
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(900)
        self._save_timer.timeout.connect(self._save)
        self._loading = False
        self.build()

    def refresh(self) -> None:
        self._reload_list()
        self._load(self.current)

    def build(self) -> None:
        t = tokens(self.ctx.theme, self.ctx.accent)
        clear_layout(self.body)
        holder = QHBoxLayout()
        holder.setSpacing(16)

        # ---------------------------------------------------------- sidebar
        side = QVBoxLayout()
        side.setSpacing(8)
        new = primary_button("Today's note", "note")
        new.clicked.connect(lambda: self._load(today()))
        side.addWidget(new)
        side.addWidget(Label("Saved notes", "Faint"))
        self.list = QListWidget()
        self.list.setMinimumWidth(190)
        self.list.setMaximumWidth(230)
        self.list.itemClicked.connect(self._on_pick)
        side.addWidget(self.list, 1)
        self.date_label = Label("", "Faint")
        side.addWidget(self.date_label)
        holder.addLayout(side)

        # ----------------------------------------------------------- editor
        editor = Card(padding=18, spacing=10)
        nav = QHBoxLayout()
        nav.setSpacing(6)
        prev = ghost_button("", "chevron-left", t.muted)
        prev.setFixedWidth(32)
        prev.clicked.connect(lambda: self._shift(-1))
        nxt = ghost_button("", "chevron-right", t.muted)
        nxt.setFixedWidth(32)
        nxt.clicked.connect(lambda: self._shift(1))
        nav.addWidget(prev)
        nav.addWidget(nxt)
        self.title = Label(pretty_date(self.current), "H2")
        nav.addWidget(self.title)
        nav.addStretch(1)
        self.status = Label("", "Faint")
        nav.addWidget(self.status)
        self.mood = QComboBox()
        for mood in MOODS:
            self.mood.addItem(mood or "Mood")
        self.mood.currentIndexChanged.connect(self._schedule_save)
        nav.addWidget(self.mood)
        editor.body().addLayout(nav)

        editor.body().addWidget(Label("Daily journal", "Faint"))
        self.journal = QPlainTextEdit()
        self.journal.setPlaceholderText("How did today go? What did you notice?")
        self.journal.setMinimumHeight(190)
        self.journal.textChanged.connect(self._schedule_save)
        editor.body().addWidget(self.journal, 1)

        row = QHBoxLayout()
        row.setSpacing(12)
        col1 = QVBoxLayout()
        col1.setSpacing(4)
        col1.addWidget(Label("Today's achievements", "Faint"))
        self.achievements = QPlainTextEdit()
        self.achievements.setPlaceholderText("Wins, however small...")
        self.achievements.setMinimumHeight(110)
        self.achievements.textChanged.connect(self._schedule_save)
        col1.addWidget(self.achievements)
        row.addLayout(col1, 1)

        col2 = QVBoxLayout()
        col2.setSpacing(4)
        col2.addWidget(Label("Tomorrow's plans", "Faint"))
        self.plans = QPlainTextEdit()
        self.plans.setPlaceholderText("The three things that matter tomorrow...")
        self.plans.setMinimumHeight(110)
        self.plans.textChanged.connect(self._schedule_save)
        col2.addWidget(self.plans)
        row.addLayout(col2, 1)
        editor.body().addLayout(row)

        actions = QHBoxLayout()
        save = primary_button("Save note", "check")
        save.clicked.connect(self._save_now)
        actions.addWidget(save)
        actions.addStretch(1)
        delete = ghost_button("Delete note", "trash", t.danger)
        delete.clicked.connect(self._delete)
        actions.addWidget(delete)
        editor.body().addLayout(actions)
        holder.addWidget(editor, 1)

        wrapper = QWidget()
        wrapper.setLayout(holder)
        self.body.addWidget(wrapper, 1)

        self._reload_list()
        self._load(self.current)

    # ------------------------------------------------------------ behaviour
    def _reload_list(self) -> None:
        if not hasattr(self, "list"):
            return
        self.list.clear()
        for day in self.db.note_dates():
            d = date.fromisoformat(day)
            item = QListWidgetItem(f"{WEEKDAYS[d.weekday()]} {d.day} "
                                   f"{MONTHS[d.month - 1][:3]}")
            item.setData(Qt.ItemDataRole.UserRole, day)
            self.list.addItem(item)
        self.date_label.setText(f"{self.list.count()} saved notes")

    def _on_pick(self, item: QListWidgetItem) -> None:
        day = item.data(Qt.ItemDataRole.UserRole)
        if day:
            self._load(date.fromisoformat(day))

    def _load(self, day: date) -> None:
        self.current = day
        self._loading = True
        note = self.db.note(day.isoformat())
        self.title.setText(pretty_date(day))
        self.journal.setPlainText(note["journal"] if note else "")
        self.achievements.setPlainText(note["achievements"] if note else "")
        self.plans.setPlainText(note["plans"] if note else "")
        mood = note["mood"] if note else ""
        idx = self.mood.findText(mood) if mood else 0
        self.mood.setCurrentIndex(max(0, idx))
        self.status.setText("Saved" if note else "")
        self._loading = False

    def _shift(self, delta: int) -> None:
        self._save()
        d = self.current + timedelta(days=delta)
        if d > today():
            return
        self._load(d)

    def _schedule_save(self) -> None:
        if self._loading:
            return
        self.status.setText("Editing...")
        self._save_timer.start()

    def _save_now(self) -> None:
        self._save_timer.stop()
        self._save()
        self.ctx.notify("Note saved", pretty_date(self.current))

    def _save(self) -> None:
        if self._loading:
            return
        journal = self.journal.toPlainText().strip()
        achievements = self.achievements.toPlainText().strip()
        plans = self.plans.toPlainText().strip()
        mood = self.mood.currentText() if self.mood.currentIndex() > 0 else ""
        if not any((journal, achievements, plans, mood)):
            return
        self.db.save_note(self.current.isoformat(), journal, achievements, plans, mood)
        self.status.setText("Saved")
        self._reload_list()

    def _delete(self) -> None:
        if confirm(self, "Delete note", "Delete this day's note?"):
            self.db.delete_note(self.current.isoformat())
            self._load(self.current)
            self._reload_list()
