"""Main dashboard: today's numbers, focus lists and streak summary."""
from __future__ import annotations

from datetime import date, timedelta

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QVBoxLayout, QWidget)

from ...config import MONTHS, WEEKDAYS_FULL, pretty_date, today
from ...services import gamification
from ...services.streak import (best_habit_streak, is_scheduled, milestone_for,
                                next_milestone, perfect_day_streak)
from .. import icons
from ..charts import ProductivityChart
from ..dialogs import HabitDialog, TaskDialog
from ..theme import accent_scale, hex_to_rgba, tokens
from ..widgets import (AnimatedBar, Card, EmptyState, HabitRow, Label, Pill,
                       ProgressRing, StatCard, TaskRow, ghost_button,
                       make_badge_chip, primary_button)
from .base import BasePage, clear_layout


class DashboardPage(BasePage):
    def __init__(self, ctx):
        super().__init__(ctx, "Dashboard", pretty_date(today()))
        self._build_header()
        self.build()

    def refresh(self) -> None:
        self.header.subtitle.setText(pretty_date(today()))
        self.build()

    def _build_header(self) -> None:
        """Header extras are created once; build() only updates their text."""
        t = tokens(self.ctx.theme, self.ctx.accent)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(2)
        self.greeting_label = Label("", "PageTitle")
        self.summary_label = Label("", "Muted")
        ll.addWidget(self.greeting_label)
        ll.addWidget(self.summary_label)
        self.header.row.insertWidget(0, left)
        self.header.title.hide()
        self.header.subtitle.hide()

        actions = QWidget()
        al = QHBoxLayout(actions)
        al.setContentsMargins(0, 0, 0, 0)
        al.setSpacing(8)
        new_habit = ghost_button("New habit", "plus", t.muted)
        new_habit.clicked.connect(self._new_habit)
        new_task = primary_button("New task", "plus")
        new_task.clicked.connect(self._new_task)
        al.addWidget(new_habit)
        al.addWidget(new_task)
        self.header.row.addWidget(actions)

    # ----------------------------------------------------------------- build
    def build(self) -> None:
        clear_layout(self.body)
        t = tokens(self.ctx.theme, self.ctx.accent)
        db = self.db
        day = today()
        db.refresh_daily_stats(day.isoformat())
        stats = db.stats_for(day.isoformat())
        habits = db.habit_scheduled_today(day)
        logs = db.logs_for_date(day.isoformat())
        done_habits = sum(1 for h in habits
                          if logs.get(h["id"]) and logs[h["id"]]["status"] == "done")
        tasks = [task for task in db.tasks(include_completed=False)]
        due_today = [x for x in tasks
                     if x["due_date"] and x["due_date"] <= day.isoformat()]
        completed_today = int(db.scalar(
            "SELECT COUNT(*) FROM tasks WHERE completed = 1 AND "
            "substr(completed_at, 1, 10) = ?", (day.isoformat(),)))
        streak = perfect_day_streak(db)
        points = db.total_points()
        level, level_title, into, need = gamification.level_for(points)
        productivity = float(stats["productivity"]) if stats else 0.0

        # ---------------------------------------------------------- greeting
        name = db.get_setting("user_name", "").strip()
        greeting = "Good morning" if _hour() < 12 else (
            "Good afternoon" if _hour() < 18 else "Good evening")
        self.greeting_label.setText(f"{greeting}{', ' + name if name else ''}")
        self.summary_label.setText(
            f"{WEEKDAYS_FULL[day.weekday()]}, {MONTHS[day.month - 1]} "
            f"{day.day} \u00b7 {done_habits} of {len(habits)} habits done \u00b7 "
            f"{len(due_today)} task{'s' if len(due_today) != 1 else ''} due")

        # ------------------------------------------------------------ stats
        grid = QGridLayout()
        grid.setSpacing(14)
        scale = accent_scale(self.ctx.accent)
        cards = [
            StatCard("Productivity", f"{productivity:.0f}%", "chart",
                     scale["base"],
                     f"{done_habits + completed_today} completions today"),
            StatCard("Habits", f"{done_habits}/{len(habits)}", "check-square",
                     scale["bright"] if habits and done_habits == len(habits)
                     else scale["light"],
                     f"{len(habits) - done_habits} still open"),
            StatCard("Tasks", f"{completed_today}/{len(due_today)}", "list",
                     scale["deep"], f"{len(tasks)} open overall"),
            StatCard("Current streak", f"{streak} d", "flame", scale["light"],
                     milestone_for(streak) or "Building momentum"),
        ]
        for i, card in enumerate(cards):
            grid.addWidget(card, 0, i)
        self.body.addLayout(grid)

        # ------------------------------------------------- ring + chart row
        middle = QHBoxLayout()
        middle.setSpacing(14)

        ring_card = Card(padding=16)
        ring_card.setMinimumWidth(250)
        ring_holder = QHBoxLayout()
        ring = ProgressRing(140, 13, color=self.ctx.accent, track=t.surface_alt)
        ring.set_caption("TODAY")
        ring.set_value(productivity)
        ring_holder.addStretch(1)
        ring_holder.addWidget(ring)
        ring_holder.addStretch(1)
        ring_card.body().addLayout(ring_holder)
        ring_card.body().addWidget(Label(
            f"{done_habits} of {len(habits)} habits \u00b7 "
            f"{completed_today} task{'s' if completed_today != 1 else ''} done",
            "Muted", wrap=True))
        if habits and done_habits == len(habits):
            ring_card.body().addWidget(Pill("Every habit complete", "success"))
        else:
            nxt = next_milestone(streak)
            if nxt:
                ring_card.body().addWidget(
                    Label(f"{nxt[0] - streak} days to {nxt[1]}", "Faint"))
        ring_card.body().addStretch(1)
        middle.addWidget(ring_card)

        chart = ProductivityChart(self.ctx)
        middle.addWidget(chart, 1)

        momentum = Card(padding=16)
        momentum.setMinimumWidth(240)
        head = QHBoxLayout()
        head.setSpacing(8)
        head.addWidget(make_badge_chip("bolt", scale["deep"], 32))
        col = QVBoxLayout()
        col.setSpacing(2)
        col.addWidget(Label(f"Level {level} \u00b7 {level_title}", "CardTitle"))
        col.addWidget(Label(f"{points} points earned", "Faint"))
        head.addLayout(col, 1)
        momentum.body().addLayout(head)
        bar = AnimatedBar(10, color=scale["base"])
        momentum.body().addWidget(bar)
        bar.set_value(into / need * 100 if need else 0)
        momentum.body().addWidget(Label(
            f"{max(0, need - into)} points to the next level", "Faint"))
        momentum.body().addWidget(Label("Recent badges", "Faint"))
        badges = db.achievements()[:3]
        if badges:
            brow = QHBoxLayout()
            brow.setSpacing(6)
            for b in badges:
                brow.addWidget(make_badge_chip(b["icon"], self.ctx.accent, 30))
            brow.addStretch(1)
            momentum.body().addLayout(brow)
        else:
            momentum.body().addWidget(Label("No badges yet \u2014 keep going", "Faint"))
        momentum.body().addStretch(1)
        middle.addWidget(momentum)
        self.body.addLayout(middle)

        # ------------------------------------------------------ focus lists
        lower = QHBoxLayout()
        lower.setSpacing(14)

        habits_card = Card(padding=16)
        hh = QHBoxLayout()
        hh.addWidget(Label("Today's habits", "CardTitle"))
        hh.addStretch(1)
        view = ghost_button("View all", "arrow-right", t.muted)
        view.clicked.connect(lambda: self.ctx.navigate.emit(1))
        hh.addWidget(view)
        habits_card.body().addLayout(hh)
        if not habits:
            habits_card.body().addWidget(EmptyState(
                "check-square", "No habits today",
                "Add a habit or schedule one for today."))
        else:
            for h in habits[:5]:
                row = HabitRow(self.ctx, h)
                row.changed.connect(self.refresh)
                habits_card.body().addWidget(row)
            if len(habits) > 5:
                more = ghost_button(f"+{len(habits) - 5} more habits",
                                    None, t.muted)
                more.clicked.connect(lambda: self.ctx.navigate.emit(1))
                habits_card.body().addWidget(more)
        lower.addWidget(habits_card, 3)

        tasks_card = Card(padding=16)
        th = QHBoxLayout()
        th.addWidget(Label("Focus tasks", "CardTitle"))
        th.addStretch(1)
        view_tasks = ghost_button("View all", "arrow-right", t.muted)
        view_tasks.clicked.connect(lambda: self.ctx.navigate.emit(2))
        th.addWidget(view_tasks)
        tasks_card.body().addLayout(th)
        focus = sorted(tasks, key=lambda x: (x["due_date"] or "9999",
                                             {"High": 0, "Medium": 1, "Low": 2}[x["priority"]]))
        if not focus:
            tasks_card.body().addWidget(EmptyState(
                "list", "Nothing pending", "Your task list is clear."))
        else:
            for task in focus[:5]:
                row = TaskRow(self.ctx, task)
                row.changed.connect(self.refresh)
                tasks_card.body().addWidget(row)
        lower.addWidget(tasks_card, 2)
        self.body.addLayout(lower)

        # --------------------------------------------------- routines + week
        bottom = QHBoxLayout()
        bottom.setSpacing(14)

        routines_card = Card(padding=16)
        routines_card.body().addWidget(Label("Routines today", "CardTitle"))
        for routine in db.routines():
            done, total = db.routine_progress(routine["id"])
            line = QWidget()
            ll = QVBoxLayout(line)
            ll.setContentsMargins(0, 4, 0, 4)
            ll.setSpacing(5)
            head = QHBoxLayout()
            head.addWidget(Label(routine["name"], "Muted"))
            head.addStretch(1)
            head.addWidget(Label(f"{done}/{total}", "Faint"))
            ll.addLayout(head)
            bar = AnimatedBar(7, color=self.ctx.accent)
            ll.addWidget(bar)
            bar.set_value((done / total * 100) if total else 0)
            routines_card.body().addWidget(line)
        bottom.addWidget(routines_card, 1)

        week_card = Card(padding=16)
        week_card.body().addWidget(Label("This week", "CardTitle"))
        start = day - timedelta(days=day.weekday())
        rows = db.stats_range(start, day)
        h_done = sum(r["habits_done"] for r in rows)
        h_total = sum(r["habits_total"] for r in rows)
        t_done = sum(r["tasks_done"] for r in rows)
        avg = (sum(r["productivity"] for r in rows) / len(rows)) if rows else 0
        for label, value in (
                ("Habits completed", f"{h_done} of {h_total}"),
                ("Tasks completed", str(t_done)),
                ("Average productivity", f"{avg:.0f}%"),
                ("Points this week", f"{gamification.weekly_points(db)}")):
            line = QHBoxLayout()
            line.addWidget(Label(label, "Muted"))
            line.addStretch(1)
            line.addWidget(Label(value, "SectionTitle"))
            week_card.body().addLayout(line)
        best, streak_value = best_habit_streak(db)
        if best:
            week_card.body().addWidget(Label(
                f"Best habit streak: {best['name']} \u00b7 {streak_value} days", "Faint"))
        bottom.addWidget(week_card, 1)
        self.body.addLayout(bottom)
        self.body.addStretch(1)

    # -------------------------------------------------------------- actions
    def _new_habit(self) -> None:
        if HabitDialog(self.ctx, parent=self.window()).exec():
            self.refresh()

    def _new_task(self) -> None:
        if TaskDialog(self.ctx, parent=self.window()).exec():
            self.refresh()


def _hour() -> int:
    from datetime import datetime
    return datetime.now().hour
