"""Matplotlib chart widgets, styled to match the active theme."""
from __future__ import annotations

from datetime import date, timedelta

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QSizePolicy, QVBoxLayout, QWidget

from ..config import WEEKDAYS, today
from .theme import chart_palette, tokens
from .widgets import Card, Label

import matplotlib

matplotlib.rcParams["font.family"] = ["Segoe UI", "Arial", "sans-serif"]
matplotlib.rcParams["axes.unicode_minus"] = False


def mpl_color(color):
    """Convert a CSS hex/rgba() colour into something matplotlib accepts."""
    if isinstance(color, str) and color.startswith("rgba("):
        parts = color[5:].rstrip(")").split(",")
        r, g, b = (int(float(p)) / 255 for p in parts[:3])
        a = float(parts[3]) if len(parts) > 3 else 1.0
        if a > 1:
            a /= 255
        return (r, g, b, a)
    return color


class ChartCanvas(FigureCanvasQTAgg):
    def __init__(self, ctx, height: int = 190, parent=None):
        self.ctx = ctx
        self.fig = Figure(figsize=(4.2, height / 100), dpi=100)
        self.fig.set_facecolor("none")
        self.ax = self.fig.add_subplot(111)
        super().__init__(self.fig)
        self.setParent(parent)
        self.setStyleSheet("background: transparent;")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMinimumHeight(height)
        self.setMaximumHeight(height + 20)
        self.palette = chart_palette(ctx.theme, ctx.accent)
        self._height = height
        self._hover = None
        self._hover_data = []
        self.mpl_connect("motion_notify_event", self._on_motion)
        self.mpl_connect("figure_leave_event", self._clear_hover)

    # ----------------------------------------------------------- primitives
    def reset(self) -> None:
        self.fig.clear()
        self.ax = self.fig.add_subplot(111)
        self.ax.set_facecolor("none")
        self.ax.tick_params(colors=self.palette["text"], labelsize=8.5,
                            length=0, pad=6)
        for spine in self.ax.spines.values():
            spine.set_visible(False)
        self.ax.set_axisbelow(True)
        self.fig.subplots_adjust(left=0.09, right=0.98, top=0.9, bottom=0.2)

    def empty(self, message: str = "No data yet") -> None:
        self.reset()
        self.ax.axis("off")
        self.ax.text(0.5, 0.5, message, ha="center", va="center",
                     color=self.palette["text"], fontsize=10,
                     transform=self.ax.transAxes)
        self._hover_data = []
        self.draw_idle()

    def _grid(self) -> None:
        self.ax.grid(axis="y", color=self.palette["grid"], linewidth=0.8, zorder=0)
        self.ax.grid(axis="x", visible=False)

    def _on_motion(self, event) -> None:
        if event.inaxes is not self.ax or not self._hover_data:
            return
        if getattr(event, "xdata", None) is None:
            return
        idx = int(round(event.xdata))
        if not (0 <= idx < len(self._hover_data)):
            return
        if self._hover == idx:
            return
        self._hover = idx
        label, value, x = self._hover_data[idx]
        if self._annot is None:
            self._annot = self.ax.annotate(
                f"{label}\n{value}", (x, value),
                xytext=(0, 10), textcoords="offset points",
                ha="center", fontsize=8.5,
                color=self.palette["text_strong"],
                bbox=dict(boxstyle="round,pad=0.4", fc=self.palette["surface"],
                          ec=self.palette["grid"], lw=0.8))
        else:
            self._annot.set_text(f"{label}\n{value}")
            self._annot.xy = (x, value)
        self._annot.set_visible(True)
        self.draw_idle()

    def _clear_hover(self, _event=None) -> None:
        if getattr(self, "_annot", None) is not None:
            self._annot.set_visible(False)
            self.draw_idle()
        self._hover = None


class ChartCard(Card):
    """Card with a heading and an embedded matplotlib canvas."""

    def __init__(self, ctx, title: str, subtitle: str = "", height: int = 190,
                 parent=None):
        super().__init__(parent, padding=16, spacing=8)
        head = QVBoxLayout()
        head.setSpacing(1)
        head.addWidget(Label(title, "CardTitle"))
        self.subtitle_label = Label(subtitle, "CardSubtitle")
        head.addWidget(self.subtitle_label)
        self.body().addLayout(head)
        self.canvas = ChartCanvas(ctx, height)
        self.canvas._annot = None
        self.body().addWidget(self.canvas)

    def set_subtitle(self, text: str) -> None:
        self.subtitle_label.setText(text)


class ProductivityChart(ChartCard):
    """Bars of daily productivity for the current week."""

    def __init__(self, ctx, parent=None, height: int = 185):
        super().__init__(ctx, "Weekly productivity",
                         "Productivity per day this week", height, parent)
        self.ctx = ctx
        self.refresh()

    def refresh(self) -> None:
        pal = self.canvas.palette
        start = today() - timedelta(days=today().weekday())
        rows = self.ctx.db.stats_range(start, start + timedelta(days=6))
        data = {r["stat_date"]: float(r["productivity"] or 0) for r in rows}
        labels = WEEKDAYS
        values = []
        for i in range(7):
            d = start + timedelta(days=i)
            values.append(data.get(d.isoformat(), 0.0))
        c = self.canvas
        c.reset()
        c._annot = None
        if not any(values):
            c.empty("Complete a habit to see your week")
            return
        c._grid()
        xs = list(range(7))
        colors = []
        for i, v in enumerate(values):
            d = start + timedelta(days=i)
            base = pal["accent"] if d <= today() else pal["muted"]
            colors.append(base if v > 0 else pal["grid"])
        c.ax.bar(xs, values, color=colors, width=0.55, zorder=3,
                 edgecolor="none", linewidth=0)
        avg = sum(values) / max(1, len([v for v in values if v > 0]))
        if avg > 0:
            c.ax.axhline(avg, color=pal["accent"], lw=1, ls=(0, (3, 4)),
                         alpha=0.5, zorder=2)
        c.ax.set_ylim(0, 105)
        c.ax.set_yticks([0, 50, 100])
        c.ax.set_xticks(xs)
        c.ax.set_xticklabels([WEEKDAYS[i] for i in range(7)],
                             color=pal["text"], fontsize=8.5)
        for i, v in enumerate(values):
            if v > 0:
                c.ax.text(i, min(v + 4, 100), f"{v:.0f}%", ha="center",
                          va="bottom", fontsize=7.6, color=pal["text"])
        c._hover_data = [(WEEKDAYS[i], f"{values[i]:.0f}%", i) for i in range(7)]
        c.draw_idle()


class TrendChart(ChartCard):
    """30-day productivity trend with a 7-day moving average."""

    def __init__(self, ctx, parent=None, days: int = 30, height: int = 200):
        super().__init__(ctx, "Productivity trend",
                         f"Last {days} days", height, parent)
        self.ctx = ctx
        self.days = days
        self.refresh()

    def refresh(self) -> None:
        pal = self.canvas.palette
        end = today()
        start = end - timedelta(days=self.days - 1)
        rows = self.ctx.db.stats_range(start, end)
        data = {r["stat_date"]: float(r["productivity"] or 0) for r in rows}
        values = []
        for i in range(self.days):
            d = start + timedelta(days=i)
            values.append(data.get(d.isoformat(), 0.0))
        c = self.canvas
        c.reset()
        c._annot = None
        if not any(values):
            c.empty("30 days of history will appear here")
            return
        c._grid()
        xs = list(range(self.days))
        c.ax.plot(xs, values, color=pal["accent"], lw=2, zorder=4,
                  solid_capstyle="round")
        c.ax.fill_between(xs, values, color=pal["accent"], alpha=0.14, zorder=2)
        window = 7
        moving = []
        for i in range(len(values)):
            chunk = values[max(0, i - window + 1): i + 1]
            moving.append(sum(chunk) / len(chunk))
        c.ax.plot(xs, moving, color=pal["success"], lw=1.4, ls="--", zorder=5,
                  alpha=0.9)
        c.ax.set_ylim(0, 105)
        c.ax.set_yticks([0, 50, 100])
        ticks = [0, self.days // 2, self.days - 1]
        c.ax.set_xticks(ticks)
        c.ax.set_xticklabels([(start + timedelta(days=t)).strftime("%d %b")
                              for t in ticks], color=pal["text"], fontsize=8.5)
        c._hover_data = [((start + timedelta(days=i)).strftime("%a %d %b"),
                          f"{v:.0f}%", i) for i, v in enumerate(values)]
        c.draw_idle()


class DonutChart(ChartCard):
    """Donut split of completed vs remaining items."""

    def __init__(self, ctx, title: str, subtitle: str = "", height: int = 185,
                 parent=None):
        super().__init__(ctx, title, subtitle, height, parent)
        self.ctx = ctx
        self.set_parts([("Done", 0), ("Open", 0)])

    def set_parts(self, parts: list[tuple[str, float]]) -> None:
        pal = self.canvas.palette
        c = self.canvas
        c.reset()
        c._annot = None
        c.ax.axis("off")
        values = [max(0.0, v) for _l, v in parts]
        total = sum(values)
        if total <= 0:
            c.empty("Nothing tracked yet")
            return
        colors = [pal["success"], pal["grid"]]
        if len(parts) > 2:
            colors = [pal["success"], pal["warning"], pal["danger"], pal["accent"]]
        colors = [mpl_color(color) for color in colors]
        wedges, _ = c.ax.pie(
            values, colors=colors[:len(values)], startangle=90,
            counterclock=False, wedgeprops=dict(width=0.30, edgecolor="none"))
        c.ax.text(0, 0.06, f"{values[0]:.0f}", ha="center", va="center",
                  fontsize=22, fontweight="bold", color=pal["text_strong"])
        c.ax.text(0, -0.20, parts[0][0].lower(), ha="center", va="center",
                  fontsize=8.5, color=pal["text"])
        c.fig.subplots_adjust(left=0.02, right=0.72, top=0.96, bottom=0.04)
        c.draw_idle()


class HabitBarsChart(ChartCard):
    """Horizontal consistency ranking of the user's habits."""

    def __init__(self, ctx, parent=None, height: int = 240):
        super().__init__(ctx, "Habit consistency",
                         "Completion rate over the last 30 days", height, parent)
        self.ctx = ctx
        self.refresh()

    def refresh(self) -> None:
        pal = self.canvas.palette
        from ..services.streak import consistency

        habits = [h for h in self.ctx.db.habits() if h["status"] != "archived"][:7]
        c = self.canvas
        c.reset()
        c._annot = None
        if not habits:
            c.empty("Add a habit to see consistency")
            return
        names = [h["name"][:22] + ("\u2026" if len(h["name"]) > 22 else "")
                 for h in habits]
        values = [consistency(self.ctx.db, h, 30) for h in habits]
        colors = [h["color"] or pal["accent"] for h in habits]
        ys = list(range(len(habits)))[::-1]
        c.ax.barh(ys, values, color=colors, height=0.58, zorder=3, edgecolor="none")
        c.ax.set_yticks(ys)
        c.ax.set_yticklabels(names, color=pal["text"], fontsize=8.4)
        c.ax.set_xlim(0, 100)
        c.ax.set_xticks([0, 50, 100])
        c.ax.set_xticklabels(["0%", "50%", "100%"], color=pal["text"], fontsize=8)
        c.ax.grid(axis="x", color=pal["grid"], linewidth=0.8, zorder=0)
        c.ax.grid(axis="y", visible=False)
        for y, v in zip(ys, values):
            c.ax.text(min(v + 2, 92), y, f"{v:.0f}%", va="center", fontsize=7.6,
                      color=pal["text"])
        c.fig.subplots_adjust(left=0.30, right=0.97, top=0.94, bottom=0.14)
        c._hover_data = []
        c.draw_idle()


class VolumeChart(ChartCard):
    """Grouped bars: habits, tasks and routine items completed per day."""

    def __init__(self, ctx, parent=None, days: int = 7, height: int = 200):
        super().__init__(ctx, "Daily volume",
                         "Habits, tasks and routines completed", height, parent)
        self.ctx = ctx
        self.days = days
        self.refresh()

    def refresh(self) -> None:
        pal = self.canvas.palette
        end = today()
        start = end - timedelta(days=self.days - 1)
        rows = self.ctx.db.stats_range(start, end)
        data = {r["stat_date"]: r for r in rows}
        labels, habits, tasks, routines = [], [], [], []
        for i in range(self.days):
            d = start + timedelta(days=i)
            r = data.get(d.isoformat())
            labels.append(d.strftime("%a"))
            habits.append(r["habits_done"] if r else 0)
            tasks.append(r["tasks_done"] if r else 0)
            routines.append(r["routines_done"] if r else 0)
        c = self.canvas
        c.reset()
        c._annot = None
        if not any(habits) and not any(tasks) and not any(routines):
            c.empty("Your activity will show up here")
            return
        c._grid()
        xs = list(range(self.days))
        width = 0.26
        c.ax.bar([x - width for x in xs], habits, width=width, color=pal["accent"],
                 label="Habits", zorder=3, edgecolor="none")
        c.ax.bar(xs, tasks, width=width, color=pal["success"], label="Tasks",
                 zorder=3, edgecolor="none")
        c.ax.bar([x + width for x in xs], routines, width=width,
                 color=pal["warning"], label="Routines", zorder=3, edgecolor="none")
        c.ax.set_xticks(xs)
        c.ax.set_xticklabels(labels, color=pal["text"], fontsize=8.5)
        c.ax.legend(loc="upper left", frameon=False, fontsize=8,
                    labelcolor=pal["text"], ncol=3,
                    bbox_to_anchor=(0, 1.16), handlelength=1)
        c.fig.subplots_adjust(left=0.08, right=0.98, top=0.82, bottom=0.16)
        c._hover_data = [(labels[i], f"{habits[i]} habits", i) for i in range(len(xs))]
        c.draw_idle()


class StreakHistoryChart(ChartCard):
    """Points earned per week over the last eight weeks."""

    def __init__(self, ctx, parent=None, height: int = 200):
        super().__init__(ctx, "Points history", "Earned per week", height, parent)
        self.ctx = ctx
        self.refresh()

    def refresh(self) -> None:
        pal = self.canvas.palette
        end = today()
        start = end - timedelta(days=55)
        rows = self.ctx.db.stats_range(start, end)
        buckets: dict[str, int] = {}
        for r in rows:
            d = date.fromisoformat(r["stat_date"])
            key = (d - timedelta(days=d.weekday())).isoformat()
            buckets[key] = buckets.get(key, 0) + int(r["points"] or 0)
        c = self.canvas
        c.reset()
        c._annot = None
        if not buckets:
            c.empty("Earn points by completing habits")
            return
        c._grid()
        keys = sorted(buckets)
        values = [buckets[k] for k in keys]
        xs = list(range(len(keys)))
        c.ax.bar(xs, values, color=pal["accent"], width=0.55, zorder=3,
                 edgecolor="none")
        labels = [date.fromisoformat(k).strftime("%d %b") for k in keys]
        c.ax.set_xticks(xs)
        c.ax.set_xticklabels(labels, color=pal["text"], fontsize=8)
        c.ax.set_ylim(0, max(values) * 1.25 + 5)
        c._hover_data = [(labels[i], f"{values[i]} pts", i) for i in range(len(xs))]
        c.draw_idle()
