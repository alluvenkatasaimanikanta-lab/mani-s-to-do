"""Habit management: search, filters and full CRUD."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QPushButton, QVBoxLayout,
                               QWidget)

from ...config import today
from ...services.streak import consistency, schedule_label
from ..dialogs import HabitDialog
from ..theme import accent_scale, tokens
from ..widgets import (Card, EmptyState, HabitRow, Label, SearchBox,
                       ghost_button, primary_button)
from .base import BasePage, clear_layout


class HabitsPage(BasePage):
    def __init__(self, ctx):
        super().__init__(ctx, "My Habits",
                         "Build routines that survive busy days.")
        self.filter = "all"
        self.search = ""
        self.category = None
        self.build()

    def refresh(self) -> None:
        self.build()

    # ------------------------------------------------------------------ build
    def build(self) -> None:
        t = tokens(self.ctx.theme, self.ctx.accent)
        db = self.db
        clear_layout(self.body)
        self.header.subtitle.setText(
            f"{len(db.habits())} habits \u00b7 {len(db.habits(True))} including archived")

        actions = QWidget()
        al = QHBoxLayout(actions)
        al.setContentsMargins(0, 0, 0, 0)
        al.setSpacing(8)
        add = primary_button("New habit", "plus")
        add.clicked.connect(self._new_habit)
        al.addWidget(add)
        self.set_header_action(actions)

        # ------------------------------------------------------- summary tiles
        habits = db.habits()
        active = [h for h in habits if h["status"] == "active"]
        scheduled = db.habit_scheduled_today(today())
        logs = db.logs_for_date(today().isoformat())
        done_today = sum(1 for h in scheduled
                         if logs.get(h["id"]) and logs[h["id"]]["status"] == "done")
        avg_consistency = (sum(consistency(db, h, 30) for h in active) / len(active)
                           if active else 0)
        longest = max((int(h["longest_streak"] or 0) for h in habits), default=0)
        summary = QHBoxLayout()
        summary.setSpacing(12)
        scale = accent_scale(self.ctx.accent)
        for label, value, color in (
                ("Active habits", str(len(active)), scale["base"]),
                ("Completed today", f"{done_today}/{len(scheduled)}", scale["bright"]),
                ("Average consistency", f"{avg_consistency:.0f}%", scale["light"]),
                ("Longest streak", f"{longest} days", scale["deep"])):
            card = Card(padding=14, spacing=2)
            card.body().addWidget(Label(value, "H1"))
            card.body().addWidget(Label(label, "Faint"))
            card.setStyleSheet(f"#Card {{ border-left: 3px solid {color}; }}")
            summary.addWidget(card, 1)
        self.body.addLayout(summary)

        # ------------------------------------------------------------ toolbar
        bar = Card(padding=12, spacing=8)
        row = QHBoxLayout()
        row.setSpacing(8)
        search = SearchBox("Search habits...", color=t.muted)
        search.setText(self.search)
        search.textChanged.connect(self._on_search)
        row.addWidget(search, 1)

        chips = QWidget()
        cl = QHBoxLayout(chips)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(6)
        self._chips: dict[str, QPushButton] = {}
        for key, label in (("all", "All"), ("active", "Active"),
                           ("paused", "Paused"), ("archived", "Archived")):
            chip = QPushButton(label)
            chip.setProperty("variant", "chip")
            chip.setCheckable(True)
            chip.setChecked(self.filter == key)
            chip.setCursor(Qt.CursorShape.PointingHandCursor)
            chip.clicked.connect(lambda _=False, k=key: self._set_filter(k))
            cl.addWidget(chip)
            self._chips[key] = chip
        row.addWidget(chips)

        self.cat_combo = QComboBox()
        self.cat_combo.addItem("All categories", None)
        for cat in db.categories("habit"):
            self.cat_combo.addItem(cat["name"], cat["id"])
        if self.category:
            idx = self.cat_combo.findData(self.category)
            if idx >= 0:
                self.cat_combo.setCurrentIndex(idx)
        self.cat_combo.currentIndexChanged.connect(self._on_category)
        row.addWidget(self.cat_combo)
        bar.body().addLayout(row)
        self.body.addWidget(bar)

        # --------------------------------------------------------------- list
        show_archived = self.filter == "archived"
        items = db.habits(include_archived=True)
        if self.filter == "active":
            items = [h for h in items if h["status"] == "active"]
        elif self.filter == "paused":
            items = [h for h in items if h["status"] == "paused"]
        elif self.filter == "archived":
            items = [h for h in items if h["status"] == "archived"]
        else:
            items = [h for h in items if h["status"] != "archived"]
        if self.category:
            items = [h for h in items if h["category_id"] == self.category]
        if self.search:
            needle = self.search.lower()
            items = [h for h in items
                     if needle in h["name"].lower()
                     or needle in (h["description"] or "").lower()
                     or needle in (h["category_name"] or "").lower()]

        if not items:
            self.body.addWidget(Card()).body().addWidget(EmptyState(
                "check-square", "No habits here",
                "Adjust the filters or create your first habit."))
            self.body.addStretch(1)
            return

        by_category: dict[str, list] = {}
        for h in items:
            by_category.setdefault(h["category_name"] or "Uncategorised", []).append(h)
        for cat_name, group in by_category.items():
            head = QHBoxLayout()
            head.addWidget(Label(cat_name, "SectionTitle"))
            head.addWidget(Label(f"{len(group)}", "Faint"))
            head.addStretch(1)
            self.body.addLayout(head)
            for habit in group:
                row = HabitRow(self.ctx, habit)
                row.changed.connect(self.refresh)
                self.body.addWidget(row)
        self.body.addStretch(1)

    # --------------------------------------------------------------- actions
    def _on_search(self, text: str) -> None:
        self.search = text
        self._rebuild_list_only()

    def _set_filter(self, key: str) -> None:
        self.filter = key
        for k, chip in self._chips.items():
            chip.setChecked(k == key)
        self._rebuild_list_only()

    def _on_category(self, _index: int) -> None:
        self.category = self.cat_combo.currentData()
        self._rebuild_list_only()

    def _rebuild_list_only(self) -> None:
        # Highlighting is cheap; a full rebuild keeps behaviour consistent.
        self.build()

    def _new_habit(self) -> None:
        if HabitDialog(self.ctx, parent=self.window()).exec():
            self.refresh()
