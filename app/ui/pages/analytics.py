"""Analytics: charts, heatmap, streaks, badges and CSV exports."""
from __future__ import annotations

import os
from datetime import date, timedelta
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QFileDialog, QGridLayout, QHBoxLayout, QLabel,
                               QVBoxLayout, QWidget)

from ...config import EXPORT_DIR, today
from ...services import export, gamification
from ...services.streak import best_habit_streak
from ..charts import (DonutChart, HabitBarsChart, ProductivityChart,
                      StreakHistoryChart, TrendChart, VolumeChart)
from ..theme import accent_scale, tokens
from ..widgets import (Card, Heatmap, Label, Pill, ghost_button, make_badge_chip,
                       primary_button)
from .base import BasePage, clear_layout


class AnalyticsPage(BasePage):
    def __init__(self, ctx):
        super().__init__(ctx, "Analytics", "The patterns behind your progress.")
        self.build()

    def refresh(self) -> None:
        self.build()

    def build(self) -> None:
        t = tokens(self.ctx.theme, self.ctx.accent)
        db = self.db
        clear_layout(self.body)

        actions = QWidget()
        al = QHBoxLayout(actions)
        al.setContentsMargins(0, 0, 0, 0)
        al.setSpacing(8)
        report = ghost_button("Export report", "download", t.muted)
        report.clicked.connect(self._export_report)
        everything = primary_button("Export all data", "download")
        everything.clicked.connect(self._export_all)
        al.addWidget(report)
        al.addWidget(everything)
        self.set_header_action(actions)

        # ------------------------------------------------------------- KPIs
        end = today()
        start = end - timedelta(days=29)
        rows = db.stats_range(start, end)
        avg = (sum(r["productivity"] for r in rows) / len(rows)) if rows else 0
        habit_done = sum(r["habits_done"] for r in rows)
        habit_total = sum(r["habits_total"] for r in rows)
        rate = (habit_done / habit_total * 100) if habit_total else 0
        tasks_done = db.scalar("SELECT COUNT(*) FROM tasks WHERE completed = 1")
        best, streak_value = best_habit_streak(db)
        longest = db.scalar("SELECT COALESCE(MAX(longest_streak), 0) FROM habit_streaks")

        kpis = QHBoxLayout()
        kpis.setSpacing(12)
        scale = accent_scale(self.ctx.accent)
        for label, value, color in (
                ("30-day average", f"{avg:.0f}%", scale["base"]),
                ("Habit completion", f"{rate:.0f}%", scale["bright"]),
                ("Tasks completed", str(tasks_done), scale["deep"]),
                ("Best streak", f"{int(longest)} days", scale["light"])):
            card = Card(padding=14, spacing=2)
            card.body().addWidget(Label(value, "H1"))
            card.body().addWidget(Label(label, "Faint"))
            card.setStyleSheet(f"#Card {{ border-left: 3px solid {color}; }}")
            kpis.addWidget(card, 1)
        self.body.addLayout(kpis)

        # ----------------------------------------------------------- charts
        self.body.addWidget(TrendChart(self.ctx, days=30))

        grid = QGridLayout()
        grid.setSpacing(14)
        grid.addWidget(ProductivityChart(self.ctx), 0, 0)
        habits_card = Card(padding=16, spacing=8)
        habits_card.body().addWidget(Label("Habit status", "CardTitle"))
        habits_card.body().addWidget(Label("Today's scheduled habits", "CardSubtitle"))
        donut = DonutChart(self.ctx, "Habit status", "", height=190)
        today_logs = db.logs_for_date(today().isoformat())
        scheduled = db.habit_scheduled_today()
        done = sum(1 for h in scheduled
                   if today_logs.get(h["id"]) and today_logs[h["id"]]["status"] == "done")
        habits_card.body().addWidget(donut)
        donut.set_parts([("Completed", done), ("Remaining", max(0, len(scheduled) - done))])
        grid.addWidget(habits_card, 0, 1)
        grid.addWidget(VolumeChart(self.ctx), 1, 0)

        tasks_card = Card(padding=16, spacing=8)
        tasks_card.body().addWidget(Label("Task completion", "CardTitle"))
        total_tasks = int(db.scalar("SELECT COUNT(*) FROM tasks"))
        open_tasks = int(db.scalar("SELECT COUNT(*) FROM tasks WHERE completed = 0"))
        task_donut = DonutChart(self.ctx, "Task completion", "", height=190)
        tasks_card.body().addWidget(task_donut)
        task_donut.set_parts([("Done", total_tasks - open_tasks), ("Open", open_tasks)])
        tasks_card.body().addWidget(Label(
            f"{total_tasks - open_tasks} of {total_tasks} tasks finished", "Faint"))
        grid.addWidget(tasks_card, 1, 1)
        self.body.addLayout(grid)

        # --------------------------------------------------------- heatmap
        heat_card = Card(padding=16, spacing=8)
        head = QHBoxLayout()
        head.addWidget(Label("Productivity heatmap", "CardTitle"))
        head.addStretch(1)
        legend = QHBoxLayout()
        legend.setSpacing(4)
        legend.addWidget(Label("Less", "Faint"))
        for alpha in (0.18, 0.4, 0.6, 0.85, 1.0):
            dot = QLabel()
            dot.setFixedSize(11, 11)
            from ...ui.theme import hex_to_rgba
            dot.setStyleSheet(f"background: {hex_to_rgba(self.ctx.accent, alpha)};"
                              f"border-radius: 3px;")
            legend.addWidget(dot)
        legend.addWidget(Label("More", "Faint"))
        head.addLayout(legend)
        heat_card.body().addLayout(head)
        heat = Heatmap(self.ctx, weeks=18)
        heat_card.body().addWidget(heat)
        heat_card.body().addWidget(Label(
            "Each square is a day. Hover for the exact score, click to open that "
            "day in the calendar.", "Faint", wrap=True))
        self.body.addWidget(heat_card)

        # ----------------------------------------------------- streaks list
        streak_card = Card(padding=16, spacing=8)
        streak_card.body().addWidget(Label("Streak history", "CardTitle"))
        streaks = db.q(
            "SELECT s.*, h.name FROM habit_streaks s JOIN habits h "
            "ON h.id = s.habit_id WHERE h.status = 'active' "
            "ORDER BY s.current_streak DESC LIMIT 6")
        if streaks:
            for row in streaks:
                line = QHBoxLayout()
                line.addWidget(Label(row["name"], "Muted"))
                line.addStretch(1)
                line.addWidget(Label(f"now {row['current_streak']}", "Faint"))
                line.addWidget(Pill(f"best {row['longest_streak']}", "accent"))
                line.addWidget(Label(f"{row['total_success']} total", "Faint"))
                streak_card.body().addLayout(line)
        else:
            streak_card.body().addWidget(Label("No streaks yet", "Faint"))
        self.body.addWidget(streak_card)

        grid2 = QGridLayout()
        grid2.setSpacing(14)
        grid2.addWidget(HabitBarsChart(self.ctx), 0, 0)
        grid2.addWidget(StreakHistoryChart(self.ctx), 0, 1)
        self.body.addLayout(grid2)

        # ---------------------------------------------------------- badges
        badges_card = Card(padding=16, spacing=10)
        head = QHBoxLayout()
        head.addWidget(Label("Achievements", "CardTitle"))
        head.addStretch(1)
        level, level_title, into, need = gamification.level_for(db.total_points())
        head.addWidget(Pill(f"Level {level} \u00b7 {level_title}", "accent"))
        badges_card.body().addLayout(head)
        earned = {a["key"] for a in db.achievements()}
        grid3 = QGridLayout()
        grid3.setSpacing(10)
        for i, (key, title, desc, icon_name) in enumerate(gamification.BADGES):
            unlocked = key in earned
            tile = QWidget()
            tl = QHBoxLayout(tile)
            tl.setContentsMargins(0, 4, 0, 4)
            tl.setSpacing(9)
            tl.addWidget(make_badge_chip(icon_name,
                                         self.ctx.accent if unlocked else t.faint, 30))
            col = QVBoxLayout()
            col.setSpacing(0)
            col.addWidget(Label(title, "Muted" if not unlocked else "SectionTitle"))
            col.addWidget(Label(desc, "Faint"))
            tl.addLayout(col, 1)
            grid3.addWidget(tile, i // 3, i % 3)
        badges_card.body().addLayout(grid3)
        self.body.addWidget(badges_card)
        self.body.addStretch(1)

    # ------------------------------------------------------------- exports
    def _export_report(self) -> None:
        default = str(EXPORT_DIR / f"momentum_report_{today().isoformat()}.csv")
        path, _ = QFileDialog.getSaveFileName(self, "Export productivity report",
                                              default, "CSV files (*.csv)")
        if not path:
            return
        start = today() - timedelta(days=29)
        produced = export.export_report(self.db, Path(path).parent, start, today())
        try:
            if str(produced) != path:
                os.replace(produced, path)
        except OSError:
            path = str(produced)
        self.ctx.notify("Report exported", path)

    def _export_all(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Choose export folder",
                                                  str(EXPORT_DIR))
        if not folder:
            return
        out = export.export_all(self.db, folder)
        self.ctx.notify("Data exported", str(out))
