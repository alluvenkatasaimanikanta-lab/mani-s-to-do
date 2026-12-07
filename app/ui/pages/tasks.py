"""To-do list with priorities, deadlines, filters and completed section."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from ...config import PRIORITIES, today
from ..dialogs import TaskDialog
from ..theme import accent_scale, tokens
from ..widgets import (Card, EmptyState, Label, SearchBox, TaskRow,
                       ghost_button, primary_button)
from .base import BasePage, clear_layout


class TasksPage(BasePage):
    def __init__(self, ctx):
        super().__init__(ctx, "To-Do Tasks", "Prioritise, schedule and finish.")
        self.filter = "pending"
        self.search = ""
        self.priority = None
        self.category = None
        self.build()

    def refresh(self) -> None:
        self.build()

    # ----------------------------------------------------------------- build
    def build(self) -> None:
        t = tokens(self.ctx.theme, self.ctx.accent)
        db = self.db
        clear_layout(self.body)
        all_tasks = db.tasks()
        pending = [x for x in all_tasks if not x["completed"]]
        done = [x for x in all_tasks if x["completed"]]
        overdue = [x for x in pending if x["due_date"] and x["due_date"] < today().isoformat()]
        self.header.subtitle.setText(
            f"{len(pending)} open \u00b7 {len(overdue)} overdue \u00b7 {len(done)} completed")

        actions = QWidget()
        al = QHBoxLayout(actions)
        al.setContentsMargins(0, 0, 0, 0)
        al.setSpacing(8)
        add = primary_button("New task", "plus")
        add.clicked.connect(self._new_task)
        al.addWidget(add)
        self.set_header_action(actions)

        # ------------------------------------------------------- summary tiles
        summary = QHBoxLayout()
        summary.setSpacing(12)
        scale = accent_scale(self.ctx.accent)
        for label, value, color in (
                ("Open tasks", str(len(pending)), scale["base"]),
                ("Due today", str(len([x for x in pending
                                       if x["due_date"] == today().isoformat()])),
                 scale["light"]),
                ("Overdue", str(len(overdue)), t.danger),
                ("Completed", str(len(done)), t.success)):
            card = Card(padding=14, spacing=2)
            card.body().addWidget(Label(value, "H1"))
            card.body().addWidget(Label(label, "Faint"))
            card.setStyleSheet(f"#Card {{ border-left: 3px solid {color}; }}")
            summary.addWidget(card, 1)
        self.body.addLayout(summary)

        # ------------------------------------------------------------- toolbar
        bar = Card(padding=12, spacing=8)
        row = QHBoxLayout()
        row.setSpacing(8)
        search = SearchBox("Search tasks...", color=t.muted)
        search.setText(self.search)
        search.textChanged.connect(self._on_search)
        row.addWidget(search, 1)

        chips = QWidget()
        cl = QHBoxLayout(chips)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(6)
        self._chips: dict[str, QPushButton] = {}
        for key, label in (("all", "All"), ("pending", "Pending"),
                           ("today", "Today"), ("overdue", "Overdue"),
                           ("completed", "Completed")):
            chip = QPushButton(label)
            chip.setProperty("variant", "chip")
            chip.setCheckable(True)
            chip.setChecked(self.filter == key)
            chip.setCursor(Qt.CursorShape.PointingHandCursor)
            chip.clicked.connect(lambda _=False, k=key: self._set_filter(k))
            cl.addWidget(chip)
            self._chips[key] = chip
        row.addWidget(chips)

        self.priority_combo = QComboBox()
        self.priority_combo.addItem("Any priority", None)
        for p in PRIORITIES:
            self.priority_combo.addItem(p, p)
        if self.priority:
            idx = self.priority_combo.findData(self.priority)
            if idx >= 0:
                self.priority_combo.setCurrentIndex(idx)
        self.priority_combo.currentIndexChanged.connect(self._on_priority)
        row.addWidget(self.priority_combo)

        self.cat_combo = QComboBox()
        self.cat_combo.addItem("All categories", None)
        for cat in db.categories("task"):
            self.cat_combo.addItem(cat["name"], cat["id"])
        if self.category:
            idx = self.cat_combo.findData(self.category)
            if idx >= 0:
                self.cat_combo.setCurrentIndex(idx)
        self.cat_combo.currentIndexChanged.connect(self._on_category)
        row.addWidget(self.cat_combo)
        bar.body().addLayout(row)
        self.body.addWidget(bar)

        # -------------------------------------------------------------- lists
        if self.filter == "pending":
            items = pending
        elif self.filter == "today":
            items = [x for x in pending if x["due_date"] == today().isoformat()]
        elif self.filter == "overdue":
            items = overdue
        elif self.filter == "completed":
            items = done
        else:
            items = all_tasks
        items = self._apply_filters(items)
        show_completed_section = self.filter in ("all", "pending")

        if show_completed_section:
            open_items = [x for x in items if not x["completed"]]
            if open_items:
                self.body.addLayout(self._section_head("Pending", len(open_items)))
                for task in open_items:
                    row = TaskRow(self.ctx, task)
                    row.changed.connect(self.refresh)
                    self.body.addWidget(row)
            else:
                empty = Card()
                empty.body().addWidget(EmptyState(
                    "check", "All clear", "No open tasks match these filters."))
                self.body.addWidget(empty)

            completed_items = [x for x in done if self._matches(x)]
            if completed_items:
                self.body.addLayout(self._section_head("Completed",
                                                       len(completed_items)))
                for task in completed_items[:40]:
                    row = TaskRow(self.ctx, task)
                    row.changed.connect(self.refresh)
                    self.body.addWidget(row)
        else:
            if not items:
                empty = Card()
                empty.body().addWidget(EmptyState(
                    "list", "Nothing here",
                    "Try another filter or add a new task."))
                self.body.addWidget(empty)
            for task in items:
                row = TaskRow(self.ctx, task)
                row.changed.connect(self.refresh)
                self.body.addWidget(row)
        self.body.addStretch(1)

    # -------------------------------------------------------------- helpers
    def _matches(self, task) -> bool:
        if self.priority and task["priority"] != self.priority:
            return False
        if self.category and task["category_id"] != self.category:
            return False
        if self.search:
            needle = self.search.lower()
            if not (needle in task["title"].lower()
                    or needle in (task["description"] or "").lower()
                    or needle in (task["category_name"] or "").lower()):
                return False
        return True

    def _apply_filters(self, items):
        return [x for x in items if self._matches(x)]

    def _section_head(self, title: str, count: int) -> QHBoxLayout:
        box = QHBoxLayout()
        box.setContentsMargins(2, 6, 2, 0)
        box.addWidget(Label(title, "SectionTitle"))
        box.addWidget(Label(str(count), "Faint"))
        box.addStretch(1)
        return box

    def _on_search(self, text: str) -> None:
        self.search = text
        self.build()

    def _set_filter(self, key: str) -> None:
        self.filter = key
        self.build()

    def _on_priority(self, _i: int) -> None:
        self.priority = self.priority_combo.currentData()
        self.build()

    def _on_category(self, _i: int) -> None:
        self.category = self.cat_combo.currentData()
        self.build()

    def _new_task(self) -> None:
        if TaskDialog(self.ctx, parent=self.window()).exec():
            self.refresh()
