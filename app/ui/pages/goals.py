"""Goal tracking with habit links and progress."""
from __future__ import annotations

from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QGridLayout, QHBoxLayout, QPushButton,
                               QVBoxLayout, QWidget)

from ...config import human_delta, today
from ..dialogs import GoalDialog, confirm
from ..theme import hex_to_rgba, tokens
from ..widgets import (AnimatedBar, Card, EmptyState, Label, Pill,
                       ghost_button, icon_button, primary_button)
from .base import BasePage, clear_layout


class GoalsPage(BasePage):
    def __init__(self, ctx):
        super().__init__(ctx, "Goals", "Long-term outcomes, measured every day.")
        self.filter = "active"
        self.build()

    def refresh(self) -> None:
        self.build()

    def build(self) -> None:
        t = tokens(self.ctx.theme, self.ctx.accent)
        db = self.db
        clear_layout(self.body)

        goals = db.goals()
        active = [g for g in goals if g["status"] == "active"]
        completed = [g for g in goals if g["status"] == "completed"]
        self.header.subtitle.setText(
            f"{len(active)} in progress \u00b7 {len(completed)} achieved")

        actions = QWidget()
        al = QHBoxLayout(actions)
        al.setContentsMargins(0, 0, 0, 0)
        al.setSpacing(8)
        add = primary_button("New goal", "plus")
        add.clicked.connect(self._new_goal)
        al.addWidget(add)
        self.set_header_action(actions)

        bar = Card(padding=10, spacing=4)
        row = QHBoxLayout()
        row.setSpacing(6)
        for key, label in (("active", "In progress"), ("completed", "Achieved"),
                           ("all", "All goals")):
            chip = QPushButton(label)
            chip.setProperty("variant", "chip")
            chip.setCheckable(True)
            chip.setChecked(self.filter == key)
            chip.setCursor(Qt.CursorShape.PointingHandCursor)
            chip.clicked.connect(lambda _=False, k=key: self._set_filter(k))
            row.addWidget(chip)
        row.addStretch(1)
        bar.body().addLayout(row)
        self.body.addWidget(bar)

        items = goals
        if self.filter == "active":
            items = active
        elif self.filter == "completed":
            items = completed

        if not items:
            empty = Card()
            empty.body().addWidget(EmptyState(
                "target", "No goals yet",
                "Create a measurable goal and connect habits to it."))
            self.body.addWidget(empty)
            self.body.addStretch(1)
            return

        grid = QGridLayout()
        grid.setSpacing(14)
        for i, goal in enumerate(items):
            grid.addWidget(self._goal_card(goal), i // 2, i % 2)
        self.body.addLayout(grid)
        self.body.addStretch(1)

    def _goal_card(self, goal) -> Card:
        t = tokens(self.ctx.theme, self.ctx.accent)
        color = goal["color"] or self.ctx.accent
        done, target, pct = self.db.goal_progress(goal["id"])
        linked = self.db.goal_habits(goal["id"])
        is_done = goal["status"] == "completed"
        card = Card(padding=16, spacing=9)
        card.setStyleSheet(f"#Card {{ border-top: 3px solid {color}; }}")

        head = QHBoxLayout()
        head.setSpacing(8)
        col = QVBoxLayout()
        col.setSpacing(2)
        title = Label(goal["title"], "CardTitle")
        if is_done:
            f = title.font()
            f.setStrikeOut(True)
            title.setFont(f)
        col.addWidget(title)
        bits = []
        if goal["category"]:
            bits.append(goal["category"])
        if goal["target_date"]:
            bits.append(f"Target {human_delta(date.fromisoformat(goal['target_date']))}")
        col.addWidget(Label("  \u00b7  ".join(bits) or "No target date", "Faint"))
        head.addLayout(col, 1)
        if is_done:
            head.addWidget(Pill("Achieved", "success"))
        head.addWidget(self._edit_button(goal))
        delete = icon_button("trash", t.muted, "Delete goal", 15)
        delete.clicked.connect(lambda: self._delete(goal))
        head.addWidget(delete)
        card.body().addLayout(head)

        if goal["description"]:
            card.body().addWidget(Label(goal["description"], "Muted", wrap=True))

        bar = AnimatedBar(10, color=color)
        card.body().addWidget(bar)
        bar.set_value(pct * 100)
        row = QHBoxLayout()
        row.addWidget(Label(f"{done:.0f} / {target:.0f} {goal['unit']}", "Muted"))
        row.addStretch(1)
        row.addWidget(Label(f"{pct * 100:.0f}%", "SectionTitle"))
        card.body().addLayout(row)

        if linked:
            tags = QWidget()
            tl = QHBoxLayout(tags)
            tl.setContentsMargins(0, 0, 0, 0)
            tl.setSpacing(6)
            for h in linked[:4]:
                tl.addWidget(Label("\u2022 " + h["name"], "Faint"))
            tl.addStretch(1)
            card.body().addWidget(tags)
        else:
            card.body().addWidget(Label("Manual goal \u2014 update progress below",
                                        "Faint"))

        actions = QHBoxLayout()
        actions.setSpacing(6)
        if not is_done:
            step = ghost_button("+10% progress", "arrow-right", t.muted)
            step.clicked.connect(lambda: self._bump(goal, target))
            actions.addWidget(step)
            complete = primary_button("Mark achieved", "check")
            complete.clicked.connect(lambda: self._complete(goal))
            actions.addWidget(complete)
        else:
            reopen = ghost_button("Reopen goal", "restore", t.muted)
            reopen.clicked.connect(lambda: self._reopen(goal))
            actions.addWidget(reopen)
        actions.addStretch(1)
        card.body().addLayout(actions)
        return card

    def _edit_button(self, goal) -> QPushButton:
        t = tokens(self.ctx.theme, self.ctx.accent)
        btn = icon_button("edit", t.muted, "Edit goal", 15)
        btn.clicked.connect(lambda: self._edit(goal))
        return btn

    # ------------------------------------------------------------ behaviour
    def _set_filter(self, key: str) -> None:
        self.filter = key
        self.build()

    def _new_goal(self) -> None:
        if GoalDialog(self.ctx, parent=self.window()).exec():
            self.refresh()

    def _edit(self, goal) -> None:
        if GoalDialog(self.ctx, goal=dict(goal), parent=self.window()).exec():
            self.refresh()

    def _delete(self, goal) -> None:
        if confirm(self, "Delete goal",
                   f"Delete \u201c{goal['title']}\u201d? Linked habits stay intact."):
            self.db.delete_goal(goal["id"])
            self.ctx.refresh()

    def _bump(self, goal, target: float) -> None:
        current = float(goal["current_value"] or 0)
        step = max(1.0, round(target * 0.1, 1))
        self.db.update_goal(goal["id"], {"current_value": min(target, current + step)})
        self.ctx.refresh()

    def _complete(self, goal) -> None:
        self.db.update_goal(goal["id"], {"status": "completed",
                                         "current_value": goal["target_value"]})
        self.ctx.notify("Goal achieved", goal["title"])
        self.ctx.refresh()
        self.ctx.celebrate()

    def _reopen(self, goal) -> None:
        self.db.update_goal(goal["id"], {"status": "active"})
        self.ctx.refresh()
