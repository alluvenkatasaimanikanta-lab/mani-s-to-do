"""Morning / afternoon / evening / night routine tracker."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QHBoxLayout, QVBoxLayout, QWidget)

from ...config import today
from ..dialogs import RoutineDialog, RoutineItemDialog, confirm
from ..theme import accent_scale, tokens
from ..widgets import (AnimatedBar, Card, Label, Pill, ghost_button, icon_button,
                       primary_button)
from .base import BasePage, clear_layout

PERIOD_ICONS = {"Morning": "sun", "Afternoon": "sun-fill",
                "Evening": "moon", "Night": "moon"}
PERIOD_KEYS = {"Morning": "base", "Afternoon": "bright",
               "Evening": "light", "Night": "deep"}


class RoutinePage(BasePage):
    def __init__(self, ctx):
        super().__init__(ctx, "Daily Routine",
                         "Your day, structured into repeating blocks.")
        self.build()

    def refresh(self) -> None:
        self.build()

    def build(self) -> None:
        t = tokens(self.ctx.theme, self.ctx.accent)
        db = self.db
        clear_layout(self.body)

        routines = db.routines()
        done_all = total_all = 0
        for r in routines:
            d, total = db.routine_progress(r["id"])
            done_all += d
            total_all += total
        self.header.subtitle.setText(
            f"{done_all} of {total_all} routine activities done today")

        add = primary_button("New routine", "plus")
        add.clicked.connect(self._new_routine)
        self.set_header_action(add)

        # overall progress
        overview = Card(padding=16, spacing=8)
        head = QHBoxLayout()
        head.addWidget(Label("Today's routines", "CardTitle"))
        head.addStretch(1)
        pct = (done_all / total_all * 100) if total_all else 0
        head.addWidget(Label(f"{pct:.0f}%", "H2"))
        overview.body().addLayout(head)
        bar = AnimatedBar(10, color=self.ctx.accent)
        overview.body().addWidget(bar)
        bar.set_value(pct)
        overview.body().addWidget(Label(
            "Check items off as you move through the day. Each activity can "
            "notify you at its own time.", "Faint", wrap=True))
        self.body.addWidget(overview)

        grid = QHBoxLayout()
        grid.setSpacing(14)
        left = QVBoxLayout()
        left.setSpacing(14)
        right = QVBoxLayout()
        right.setSpacing(14)
        for i, routine in enumerate(routines):
            card = self._routine_card(routine)
            (left if i % 2 == 0 else right).addWidget(card)
        grid.addLayout(left, 1)
        grid.addLayout(right, 1)
        holder = QWidget()
        holder.setLayout(grid)
        self.body.addWidget(holder)
        self.body.addStretch(1)

    # ------------------------------------------------------------- routine
    def _routine_card(self, routine) -> Card:
        t = tokens(self.ctx.theme, self.ctx.accent)
        scale = accent_scale(self.ctx.accent)
        color = scale[PERIOD_KEYS.get(routine["period"], "base")]
        card = Card(padding=16, spacing=10)
        card.setStyleSheet(f"#Card {{ border-top: 3px solid {color}; }}")

        head = QHBoxLayout()
        chip = Label()
        chip.setFixedSize(32, 32)
        chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
        chip.setStyleSheet(f"background: {color}26; border-radius: 10px;")
        from .. import icons
        chip.setPixmap(icons.icon(PERIOD_ICONS.get(routine["period"], "repeat"),
                                  color, 18).pixmap(18, 18))
        head.addWidget(chip)
        col = QVBoxLayout()
        col.setSpacing(1)
        col.addWidget(Label(routine["name"], "CardTitle"))
        sub = routine["reminder_time"] or "No reminder time"
        col.addWidget(Label(f"{routine['period']} \u00b7 {sub}", "Faint"))
        head.addLayout(col, 1)

        done, total = self.db.routine_progress(routine["id"])
        head.addWidget(Pill(f"{done}/{total}", "success" if done == total and total else "accent"))

        edit = icon_button("edit", t.muted, "Rename routine", 15)
        edit.clicked.connect(lambda: self._edit_routine(routine))
        head.addWidget(edit)
        card.body().addLayout(head)

        items = self.db.routine_items(routine["id"])
        if not items:
            card.body().addWidget(Label("No activities yet.", "Faint"))
        for item in items:
            card.body().addWidget(self._item_row(item, color))
        add = ghost_button("Add activity", "plus", t.muted)
        add.clicked.connect(lambda: self._add_item(routine["id"]))
        card.body().addWidget(add)
        return card

    def _item_row(self, item, color: str) -> QWidget:
        t = tokens(self.ctx.theme, self.ctx.accent)
        holder = QWidget()
        row = QHBoxLayout(holder)
        row.setContentsMargins(0, 2, 0, 2)
        row.setSpacing(8)
        cb = QCheckBox(item["title"])
        cb.setChecked(self.db.routine_done(item["id"]))
        cb.setCursor(Qt.CursorShape.PointingHandCursor)
        cb.toggled.connect(lambda checked, i=item: self._toggle_item(i, checked))
        if cb.isChecked():
            f = cb.font()
            f.setStrikeOut(True)
            cb.setFont(f)
        row.addWidget(cb, 1)
        if item["reminder_time"]:
            row.addWidget(Label(item["reminder_time"], "Faint"))
        edit = icon_button("edit", t.faint, "Edit activity", 13)
        edit.clicked.connect(lambda: self._edit_item(item))
        row.addWidget(edit)
        delete = icon_button("trash", t.faint, "Delete activity", 13)
        delete.clicked.connect(lambda: self._delete_item(item))
        row.addWidget(delete)
        return holder

    # ------------------------------------------------------------ behaviour
    def _toggle_item(self, item, checked: bool) -> None:
        self.db.set_routine_done(item["id"], checked)
        self.ctx.refresh()
        self.ctx.celebrate()

    def _add_item(self, routine_id: int) -> None:
        if RoutineItemDialog(self.ctx, routine_id, parent=self.window()).exec():
            self.refresh()

    def _edit_item(self, item) -> None:
        if RoutineItemDialog(self.ctx, item["routine_id"], item,
                             parent=self.window()).exec():
            self.refresh()

    def _delete_item(self, item) -> None:
        if confirm(self, "Delete activity", f"Remove \u201c{item['title']}\u201d?"):
            self.db.delete_routine_item(item["id"])
            self.ctx.refresh()

    def _edit_routine(self, routine) -> None:
        if RoutineDialog(self.ctx, routine, parent=self.window()).exec():
            self.refresh()

    def _new_routine(self) -> None:
        name = f"Routine {len(self.db.routines()) + 1}"
        rid = self.db.add_routine(name, "Morning", "08:00")
        routine = self.db.routine(rid)
        if routine and RoutineDialog(self.ctx, routine, parent=self.window()).exec():
            self.refresh()
        else:
            self.ctx.refresh()
