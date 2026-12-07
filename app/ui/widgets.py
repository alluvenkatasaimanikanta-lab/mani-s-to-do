"""Reusable widgets: cards, rings, rows, heatmap, navigation, empty states."""
from __future__ import annotations

from datetime import date, timedelta

from PySide6.QtCore import (QEasingCurve, QObject, QPropertyAnimation, QRectF, QSize,
                            Qt, QTimer, Property, Signal)
from PySide6.QtGui import (QBrush, QColor, QFont, QLinearGradient, QPainter,
                           QPainterPath, QPen, QPixmap)
from PySide6.QtWidgets import (QCheckBox, QFrame, QGraphicsOpacityEffect, QHBoxLayout,
                               QLabel, QLineEdit, QMenu, QPushButton, QSizePolicy,
                               QVBoxLayout, QWidget)

from ..config import PRIORITY_COLORS, WEEKDAYS, human_delta, short_date, today
from ..services.streak import is_scheduled, schedule_label
from . import icons
from .theme import hex_to_rgba, tokens


# --------------------------------------------------------------------- basics
class Card(QFrame):
    def __init__(self, parent: QWidget | None = None, padding: int = 18,
                 spacing: int = 12, role: str = "card"):
        super().__init__(parent)
        self.setObjectName("Card")
        self.setProperty("role", role)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(padding, padding, padding, padding)
        self._layout.setSpacing(spacing)

    def body(self) -> QVBoxLayout:
        return self._layout

    def add(self, widget: QWidget) -> QWidget:
        self._layout.addWidget(widget)
        return widget


class FlatCard(QFrame):
    def __init__(self, parent: QWidget | None = None, padding: int = 14):
        super().__init__(parent)
        self.setObjectName("CardFlat")
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(padding, padding, padding, padding)
        self._layout.setSpacing(8)

    def body(self) -> QVBoxLayout:
        return self._layout


class Label(QLabel):
    def __init__(self, text: str = "", role: str = "", parent=None,
                 wrap: bool = False, size: int | None = None):
        super().__init__(text, parent)
        if role:
            self.setObjectName(role)
        self.setWordWrap(wrap)
        if size:
            f = self.font()
            f.setPixelSize(size)
            self.setFont(f)


class Pill(QLabel):
    def __init__(self, text: str, kind: str = "accent", parent=None):
        super().__init__(text, parent)
        self.setObjectName({"accent": "BadgePill", "warn": "WarnPill",
                            "danger": "DangerPill", "success": "SuccessPill"
                            }.get(kind, "BadgePill"))
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)


class Divider(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setProperty("role", "divider")
        self.setFixedHeight(1)


def primary_button(text: str, ic: str | None = None, color: str | None = None) -> QPushButton:
    btn = QPushButton(text)
    btn.setProperty("variant", "primary")
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    if ic:
        btn.setIcon(icons.icon(ic, "#ffffff", 16))
        btn.setIconSize(QSize(16, 16))
    return btn


def ghost_button(text: str = "", ic: str | None = None, color: str | None = None) -> QPushButton:
    btn = QPushButton(text)
    btn.setProperty("variant", "ghost")
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    if ic:
        btn.setIcon(icons.icon(ic, color or "#9aa3b8", 16))
        btn.setIconSize(QSize(16, 16))
    return btn


def icon_button(ic: str, color: str, tooltip: str = "", size: int = 18) -> QPushButton:
    btn = QPushButton()
    btn.setProperty("iconOnly", "true")
    btn.setIcon(icons.icon(ic, color, size))
    btn.setIconSize(QSize(size, size))
    btn.setFixedSize(size + 16, size + 16)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    if tooltip:
        btn.setToolTip(tooltip)
    return btn


class SectionHeader(QWidget):
    def __init__(self, title: str, subtitle: str = "", parent=None):
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        col = QVBoxLayout()
        col.setSpacing(1)
        col.addWidget(Label(title, "SectionTitle"))
        if subtitle:
            col.addWidget(Label(subtitle, "Faint"))
        row.addLayout(col)
        row.addStretch(1)
        self.row = row

    def add_action(self, widget: QWidget) -> QWidget:
        self.row.addWidget(widget)
        return widget


class PageHeader(QWidget):
    def __init__(self, title: str, subtitle: str, parent=None):
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)
        col = QVBoxLayout()
        col.setSpacing(2)
        self.title = Label(title, "PageTitle")
        self.subtitle = Label(subtitle, "PageSubtitle")
        col.addWidget(self.title)
        col.addWidget(self.subtitle)
        row.addLayout(col)
        row.addStretch(1)
        self.row = row

    def add_action(self, widget: QWidget) -> QWidget:
        self.row.addWidget(widget)
        return widget


class EmptyState(QWidget):
    def __init__(self, ic: str, title: str, body: str, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 30, 20, 30)
        lay.setSpacing(8)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge = QLabel()
        badge.setPixmap(icons.icon(ic, "#5d6579", 40).pixmap(40, 40))
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        head = Label(title, "SectionTitle")
        head.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub = Label(body, "Muted", wrap=True)
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(badge)
        lay.addWidget(head)
        lay.addWidget(sub)


def fade_in(widget: QWidget, duration: int = 220) -> QPropertyAnimation:
    effect = QGraphicsOpacityEffect(widget)
    widget.setGraphicsEffect(effect)
    anim = QPropertyAnimation(effect, b"opacity", widget)
    anim.setDuration(duration)
    anim.setStartValue(0.0)
    anim.setEndValue(1.0)
    anim.setEasingCurve(QEasingCurve.Type.OutCubic)
    anim.finished.connect(lambda: widget.setGraphicsEffect(None))
    anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)
    return anim


def animate_height(widget: QWidget, start: int, end: int, duration: int = 220) -> None:
    anim = QPropertyAnimation(widget, b"maximumHeight", widget)
    anim.setDuration(duration)
    anim.setStartValue(start)
    anim.setEndValue(end)
    anim.setEasingCurve(QEasingCurve.Type.OutCubic)
    anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)


# --------------------------------------------------------------- stat display
class StatCard(Card):
    def __init__(self, label: str, value: str, icon_name: str, color: str,
                 note: str = "", parent=None):
        super().__init__(parent, padding=16, spacing=6)
        self.setMinimumHeight(116)
        top = QHBoxLayout()
        top.setSpacing(8)
        chip = QLabel()
        chip.setFixedSize(30, 30)
        chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
        chip.setStyleSheet(f"background: {hex_to_rgba(color, 0.16)};"
                           f"border-radius: 9px;")
        chip.setPixmap(icons.icon(icon_name, color, 17).pixmap(17, 17))
        top.addWidget(chip)
        top.addStretch(1)
        self.value_label = Label(value, "StatValue")
        self.value_label.setStyleSheet(f"color: {color};")
        top.addWidget(self.value_label)
        self.body().addLayout(top)
        self.body().addWidget(Label(label, "StatLabel"))
        if note:
            self.note_label = Label(note, "Faint")
            self.body().addWidget(self.note_label)
        else:
            self.note_label = None
        self.body().addStretch(1)

    def set_value(self, value: str) -> None:
        self.value_label.setText(value)


class ProgressRing(QWidget):
    """Animated circular progress indicator."""

    def __init__(self, size: int = 132, thickness: int = 12, parent=None,
                 color: str = "#6c8cff", track: str = "#252d3d"):
        super().__init__(parent)
        self._value = 0.0
        self._color = color
        self._track = track
        self._thickness = thickness
        self._caption = "PRODUCTIVITY"
        self.setFixedSize(size, size)
        self._animating = False
        self._anim = QPropertyAnimation(self, b"value", self)
        self._anim.setDuration(900)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.finished.connect(self._on_anim_done)

    def _on_anim_done(self) -> None:
        self._animating = False

    def get_value(self) -> float:
        return self._value

    def set_value(self, value: float) -> None:
        value = max(0.0, min(100.0, float(value)))
        if self._animating:
            # frame from the animation itself: only store it
            self._value = value
            self.update()
            return
        if abs(value - self._value) < 0.05:
            self._value = value
            self.update()
            return
        self._anim.stop()
        self._animating = True
        self._anim.setStartValue(self._value)
        self._anim.setEndValue(value)
        self._anim.start()

    def set_caption(self, text: str) -> None:
        self._caption = text
        self.update()

    value = Property(float, get_value, set_value)

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self._thickness / 2 + 2, self._thickness / 2 + 2,
                      self.width() - self._thickness - 4,
                      self.height() - self._thickness - 4)
        pen = QPen(QColor(self._track), self._thickness, Qt.PenStyle.SolidLine,
                   Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawArc(rect, 0, 360 * 16)

        span = int(-360 * 16 * (self._value / 100.0))
        if abs(span) > 0:
            grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
            grad.setColorAt(0, QColor(self._color))
            grad.setColorAt(1, QColor(self._color).lighter(135))
            pen = QPen(QBrush(grad), self._thickness, Qt.PenStyle.SolidLine,
                       Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawArc(rect, 90 * 16, span)

        p.setPen(QColor(self.palette().color(self.foregroundRole())))
        value_font = QFont(self.font())
        value_font.setPixelSize(int(self.width() * 0.22))
        value_font.setBold(True)
        p.setFont(value_font)
        p.drawText(rect.adjusted(0, -8, 0, -8), Qt.AlignmentFlag.AlignCenter,
                   f"{self._value:.0f}%")
        cap_font = QFont(self.font())
        cap_font.setPixelSize(max(8, int(self.width() * 0.075)))
        cap_font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.8)
        p.setFont(cap_font)
        p.setPen(QColor("#8b93a7"))
        p.drawText(rect.adjusted(0, int(self.height() * 0.16), 0, 0),
                   Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
                   self._caption)


class AnimatedBar(QWidget):
    """Slim progress bar with an animated fill."""

    def __init__(self, height: int = 8, parent=None, color: str = "#6c8cff"):
        super().__init__(parent)
        self._value = 0.0
        self._color = color
        self._h = height
        self.setFixedHeight(height)
        self._animating = False
        self._anim = QPropertyAnimation(self, b"value", self)
        self._anim.setDuration(700)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.finished.connect(self._on_anim_done)

    def _on_anim_done(self) -> None:
        self._animating = False

    def get_value(self) -> float:
        return self._value

    def set_value(self, v: float) -> None:
        v = max(0.0, min(100.0, float(v)))
        if self._animating:
            self._value = v
            self.update()
            return
        if abs(v - self._value) < 0.05:
            self._value = v
            self.update()
            return
        self._anim.stop()
        self._animating = True
        self._anim.setStartValue(self._value)
        self._anim.setEndValue(v)
        self._anim.start()

    value = Property(float, get_value, set_value)

    def set_color(self, color: str) -> None:
        self._color = color
        self.update()

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self._h / 2
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(hex_to_rgba("#ffffff" if False else self._color, 0.14)))
        p.drawRoundedRect(QRectF(0, 0, self.width(), self._h), r, r)
        w = self.width() * (self._value / 100.0)
        if w > 0:
            grad = QLinearGradient(0, 0, max(w, 1), 0)
            grad.setColorAt(0, QColor(self._color))
            grad.setColorAt(1, QColor(self._color).lighter(130))
            p.setBrush(QBrush(grad))
            p.drawRoundedRect(QRectF(0, 0, max(w, self._h), self._h), r, r)


class ToggleSwitch(QCheckBox):
    """iOS-style switch built on QCheckBox paint events."""

    def __init__(self, checked: bool = False, parent=None, accent: str = "#6c8cff"):
        super().__init__(parent)
        self.setChecked(checked)
        self._accent = accent
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(42, 24)
        self.setStyleSheet("QCheckBox::indicator { width: 0px; height: 0px; }")

    def set_accent(self, color: str) -> None:
        self._accent = color

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        on = self.isChecked()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(self._accent if on else hex_to_rgba("#8b93a7", 0.35)))
        p.drawRoundedRect(QRectF(0, 1, 42, 22), 11, 11)
        x = 22 if on else 2
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(QRectF(x, 3, 18, 18))


class SearchBox(QLineEdit):
    def __init__(self, placeholder: str = "Search...", parent=None,
                 color: str = "#9aa3b8"):
        super().__init__(parent)
        self.setPlaceholderText(placeholder)
        self.setClearButtonEnabled(True)
        self.addAction(icons.icon("search", color, 16), QLineEdit.ActionPosition.LeadingPosition)
        self.setMinimumWidth(220)


class DayDots(QWidget):
    """Seven recent scheduled days for one habit; click a dot to toggle it."""

    day_clicked = Signal(str)

    def __init__(self, ctx, habit_row, days: int = 7, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.habit = dict(habit_row)
        self._days = days
        self.setFixedHeight(18)
        self.setMinimumWidth(days * 16)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMouseTracking(True)
        self._cells: list[tuple[date, str]] = []
        self._hover = -1
        self.setToolTip("Click a day to change its completion record")

    def build(self) -> None:
        self._cells = []
        logs = self.ctx.db.habit_history(self.habit["id"])
        cursor = today()
        found = 0
        while found < self._days and (today() - cursor).days < 120:
            if is_scheduled(self.habit, cursor):
                self._cells.append((cursor, logs.get(cursor.isoformat(), "")))
                found += 1
            cursor -= timedelta(days=1)
        self._cells.reverse()
        self.update()

    def mouseMoveEvent(self, event):  # noqa: N802
        idx = int(event.position().x() // 16)
        if 0 <= idx < len(self._cells):
            d, status = self._cells[idx]
            label = {"done": "Completed", "missed": "Missed", "": "Not logged"}[status]
            self.setToolTip(f"{d.strftime('%a %d %b')} \u2014 {label}")
            if idx != self._hover:
                self._hover = idx
                self.update()
        super().mouseMoveEvent(event)

    def mousePressEvent(self, event):  # noqa: N802
        idx = int(event.position().x() // 16)
        if 0 <= idx < len(self._cells):
            d, status = self._cells[idx]
            self.day_clicked.emit(d.isoformat())
        super().mousePressEvent(event)

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        t = tokens(self.ctx.theme, self.ctx.accent)
        for i, (d, status) in enumerate(self._cells):
            if status == "done":
                color = QColor(t.accent)
            elif status == "missed":
                color = QColor(hex_to_rgba(t.danger, 0.55))
            elif d == today():
                color = QColor(hex_to_rgba(t.text, 0.3))
            else:
                color = QColor(hex_to_rgba(t.text, 0.12))
            x = i * 16
            p.setPen(Qt.PenStyle.NoPen)
            if i == self._hover:
                p.setBrush(QColor(hex_to_rgba(t.text, 0.12)))
                p.drawRoundedRect(QRectF(x, 0, 14, 16), 4, 4)
            p.setBrush(color)
            p.drawRoundedRect(QRectF(x + 2, 3, 11, 11), 3.5, 3.5)


# ----------------------------------------------------------------- row cards
class HabitRow(QFrame):
    """A single habit with completion toggle, streak, schedule and actions."""

    changed = Signal()

    def __init__(self, ctx, habit_row, parent=None, day: date | None = None):
        super().__init__(parent)
        self.ctx = ctx
        self.habit = dict(habit_row)
        self.day = day or today()
        self.setObjectName("Card")
        self.setProperty("role", "row")
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setMinimumHeight(72)
        root = QHBoxLayout(self)
        root.setContentsMargins(14, 10, 12, 10)
        root.setSpacing(12)

        self.check = QPushButton()
        self.check.setFixedSize(30, 30)
        self.check.setCursor(Qt.CursorShape.PointingHandCursor)
        self.check.clicked.connect(self._toggle_today)
        root.addWidget(self.check)

        icon_chip = QLabel()
        icon_chip.setFixedSize(34, 34)
        icon_chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
        color = self.habit.get("color") or "#6c8cff"
        icon_chip.setStyleSheet(f"background: {hex_to_rgba(color, 0.15)};"
                                f"border-radius: 10px;")
        icon_chip.setPixmap(icons.icon(self.habit.get("icon") or "spark",
                                       color, 18).pixmap(18, 18))
        root.addWidget(icon_chip)

        info = QVBoxLayout()
        info.setSpacing(2)
        title_row = QHBoxLayout()
        title_row.setSpacing(6)
        self.title = Label(self.habit["name"], "SectionTitle")
        title_row.addWidget(self.title)
        status = self.habit.get("status", "active")
        if status == "paused":
            title_row.addWidget(Pill("Paused", "warn"))
        title_row.addStretch(1)
        info.addLayout(title_row)
        meta_bits = [schedule_label(self.habit)]
        if self.habit.get("category_name"):
            meta_bits.append(self.habit["category_name"])
        target = int(self.habit.get("target_value") or 0)
        if target > 1:
            meta_bits.append(f"{target} {self.habit.get('target_unit') or 'times'}")
        info.addWidget(Label("  \u00b7  ".join(meta_bits), "Faint"))
        root.addLayout(info, 1)

        self.streak_pill = Pill(f"\U0001f525 {int(self.habit.get('current_streak') or 0)}",
                                "accent")
        root.addWidget(self.streak_pill)

        self.dots = DayDots(ctx, self.habit)
        self.dots.day_clicked.connect(self._toggle_date)
        root.addWidget(self.dots)

        self.history_btn = icon_button("clock", "#9aa3b8", "View history", 16)
        self.history_btn.setProperty("hoverAction", "true")
        self.history_btn.clicked.connect(self._history)
        root.addWidget(self.history_btn)

        self.edit_btn = icon_button("edit", "#9aa3b8", "Edit habit", 16)
        self.edit_btn.setProperty("hoverAction", "true")
        self.edit_btn.clicked.connect(self._open_edit)
        root.addWidget(self.edit_btn)

        self.menu_btn = icon_button("dot", "#9aa3b8", "Habit actions", 18)
        self.menu_btn.setProperty("hoverAction", "true")
        self.menu_btn.clicked.connect(self._menu)
        root.addWidget(self.menu_btn)
        self.dots.build()
        self._refresh_state()

    # --------------------------------------------------------------- hover
    def enterEvent(self, event):  # noqa: N802
        t = tokens(self.ctx.theme, self.ctx.accent)
        self.history_btn.setIcon(icons.icon("clock", t.accent, 16))
        self.edit_btn.setIcon(icons.icon("edit", t.accent, 16))
        self.menu_btn.setIcon(icons.icon("dot", t.accent, 18))
        super().enterEvent(event)

    def leaveEvent(self, event):  # noqa: N802
        self.history_btn.setIcon(icons.icon("clock", "#9aa3b8", 16))
        self.edit_btn.setIcon(icons.icon("edit", "#9aa3b8", 16))
        self.menu_btn.setIcon(icons.icon("dot", "#9aa3b8", 18))
        super().leaveEvent(event)

    # ------------------------------------------------------------ behaviour
    def _log(self) -> str:
        row = self.ctx.db.habit_log(self.habit["id"], self.day.isoformat())
        return row["status"] if row else ""

    def _refresh_state(self) -> None:
        status = self._log()
        done = status == "done"
        t = tokens(self.ctx.theme, self.ctx.accent)
        if done:
            self.check.setIcon(icons.icon("check", "#ffffff", 16))
            self.check.setStyleSheet(
                f"QPushButton {{ background: {self.habit.get('color', t.accent)};"
                f" border: none; border-radius: 15px; }}")
            font = self.title.font()
            font.setStrikeOut(True)
            self.title.setFont(font)
        else:
            self.check.setIcon(icons.icon("check", t.muted, 15))
            self.check.setStyleSheet(
                f"QPushButton {{ background: transparent;"
                f" border: 1.6px solid {hex_to_rgba(t.text, 0.22)};"
                f" border-radius: 15px; }}")
            font = self.title.font()
            font.setStrikeOut(False)
            self.title.setFont(font)

    def _toggle_today(self) -> None:
        self._toggle_date(self.day.isoformat())

    def _toggle_date(self, day_iso: str) -> None:
        if date.fromisoformat(day_iso) > today():
            return
        row = self.ctx.db.habit_log(self.habit["id"], day_iso)
        if row is None:
            self.ctx.db.set_habit_log(self.habit["id"], day_iso, "done",
                                      int(self.habit.get("target_value") or 1))
        elif row["status"] == "done":
            self.ctx.db.set_habit_log(self.habit["id"], day_iso, None)
        else:
            self.ctx.db.set_habit_log(self.habit["id"], day_iso, "done")
        self.dots.build()
        self._refresh_state()
        self.ctx.refresh()
        self.ctx.celebrate()

    def _menu(self) -> None:
        menu = QMenu(self)
        t = tokens(self.ctx.theme, self.ctx.accent)
        menu.addAction(icons.icon("edit", t.text, 16), "Edit habit",
                       lambda: self._open_edit())
        menu.addAction(icons.icon("flag", t.text, 16), "Mark as missed",
                       lambda: self._mark_missed())
        menu.addAction(icons.icon("note", t.text, 16), "View history",
                       lambda: self._history())
        menu.addSeparator()
        if self.habit.get("status") == "paused":
            menu.addAction(icons.icon("play", t.text, 16), "Resume habit",
                           lambda: self._set_status("active"))
        else:
            menu.addAction(icons.icon("pause", t.text, 16), "Pause habit",
                           lambda: self._set_status("paused"))
        menu.addAction(icons.icon("archive", t.text, 16), "Archive habit",
                       lambda: self._set_status("archived"))
        menu.addSeparator()
        menu.addAction(icons.icon("trash", t.danger, 16), "Delete habit",
                       self._delete)
        menu.exec(self.menu_btn.mapToGlobal(self.menu_btn.rect().bottomLeft()))

    def _open_edit(self) -> None:
        from .dialogs import HabitDialog

        dialog = HabitDialog(self.ctx, habit=self.habit, parent=self.window())
        if dialog.exec():
            self.changed.emit()

    def _mark_missed(self) -> None:
        self.ctx.db.set_habit_log(self.habit["id"], self.day.isoformat(), "missed")
        self.dots.build()
        self._refresh_state()
        self.ctx.refresh()
        self.changed.emit()

    def _set_status(self, status: str) -> None:
        self.ctx.db.set_habit_status(self.habit["id"], status)
        self.ctx.notify("Habit updated", f"{self.habit['name']} is now {status}.")
        self.ctx.refresh()
        self.changed.emit()

    def _delete(self) -> None:
        from .dialogs import confirm

        if confirm(self, "Delete habit",
                   f"Delete \u201c{self.habit['name']}\u201d and all of its history? "
                   "This cannot be undone."):
            self.ctx.db.delete_habit(self.habit["id"])
            self.ctx.refresh()
            self.changed.emit()

    def _history(self) -> None:
        from .dialogs import HabitHistoryDialog

        HabitHistoryDialog(self.ctx, self.habit, self.window()).exec()


class TaskRow(QFrame):
    """A task with checkbox, priority, deadline and subtask progress."""

    changed = Signal()

    def __init__(self, ctx, task_row, parent=None, show_actions: bool = True):
        super().__init__(parent)
        self.ctx = ctx
        self.task = dict(task_row)
        self.setObjectName("Card")
        self.setProperty("role", "row")
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setMinimumHeight(64)
        root = QHBoxLayout(self)
        root.setContentsMargins(14, 10, 12, 10)
        root.setSpacing(12)

        self.check = QPushButton()
        self.check.setFixedSize(24, 24)
        self.check.setCursor(Qt.CursorShape.PointingHandCursor)
        self.check.clicked.connect(self._toggle)
        root.addWidget(self.check)

        info = QVBoxLayout()
        info.setSpacing(3)
        row1 = QHBoxLayout()
        row1.setSpacing(7)
        self.title = Label(self.task["title"], "SectionTitle")
        row1.addWidget(self.title)
        if self.task.get("recurring") and self.task["recurring"] != "none":
            row1.addWidget(Pill(self.task["recurring"].capitalize(), "accent"))
        row1.addStretch(1)
        info.addLayout(row1)

        meta = QHBoxLayout()
        meta.setSpacing(6)
        pr = self.task.get("priority", "Medium")
        meta.addWidget(Pill(pr, "danger" if pr == "High" else
                            ("warn" if pr == "Medium" else "accent")))
        if self.task.get("due_date"):
            due = self.task["due_date"]
            overdue = due < today().isoformat() and not self.task["completed"]
            label = human_delta(date.fromisoformat(due))
            if self.task.get("due_time"):
                label += f" \u00b7 {self.task['due_time']}"
            meta.addWidget(Pill(label, "danger" if overdue else "accent"))
        if self.task.get("category_name"):
            meta.addWidget(Label(self.task["category_name"], "Faint"))
        if int(self.task.get("subtask_total") or 0):
            meta.addWidget(Label(
                f"{self.task['subtask_done']}/{self.task['subtask_total']} subtasks",
                "Faint"))
        meta.addStretch(1)
        info.addLayout(meta)
        if self.task.get("description"):
            desc = Label(self.task["description"], "Muted", wrap=True)
            desc.setMaximumHeight(34)
            info.addWidget(desc)
        root.addLayout(info, 1)

        self.edit_btn = None
        self.delete_btn = None
        if show_actions:
            edit = icon_button("edit", "#9aa3b8", "Edit task", 16)
            edit.setProperty("hoverAction", "true")
            edit.clicked.connect(self._edit)
            root.addWidget(edit)
            delete = icon_button("trash", "#9aa3b8", "Delete task", 16)
            delete.setProperty("hoverAction", "true")
            delete.clicked.connect(self._delete)
            root.addWidget(delete)
            self.edit_btn, self.delete_btn = edit, delete

        self._refresh_state()

    # --------------------------------------------------------------- hover
    def enterEvent(self, event):  # noqa: N802
        t = tokens(self.ctx.theme, self.ctx.accent)
        if self.edit_btn is not None:
            self.edit_btn.setIcon(icons.icon("edit", t.accent, 16))
        if self.delete_btn is not None:
            self.delete_btn.setIcon(icons.icon("trash", t.danger, 16))
        super().enterEvent(event)

    def leaveEvent(self, event):  # noqa: N802
        if self.edit_btn is not None:
            self.edit_btn.setIcon(icons.icon("edit", "#9aa3b8", 16))
        if self.delete_btn is not None:
            self.delete_btn.setIcon(icons.icon("trash", "#9aa3b8", 16))
        super().leaveEvent(event)

    def _refresh_state(self) -> None:
        t = tokens(self.ctx.theme, self.ctx.accent)
        done = bool(self.task["completed"])
        if done:
            self.check.setIcon(icons.icon("check", "#ffffff", 14))
            self.check.setStyleSheet(
                f"QPushButton {{ background: {t.success}; border: none;"
                f" border-radius: 12px; }}")
            f = self.title.font()
            f.setStrikeOut(True)
            self.title.setFont(f)
        else:
            self.check.setIcon(icons.icon("check", t.muted, 13))
            self.check.setStyleSheet(
                f"QPushButton {{ background: transparent;"
                f" border: 1.6px solid {hex_to_rgba(t.text, 0.22)};"
                f" border-radius: 12px; }}")

    def _toggle(self) -> None:
        self.ctx.db.set_task_completed(self.task["id"], not self.task["completed"])
        if not self.task["completed"]:
            self.ctx.notify("Task complete", self.task["title"])
        self.ctx.refresh()
        self.ctx.celebrate()
        self.changed.emit()

    def _edit(self) -> None:
        from .dialogs import TaskDialog

        if TaskDialog(self.ctx, task=self.task, parent=self.window()).exec():
            self.changed.emit()

    def _delete(self) -> None:
        from .dialogs import confirm

        if confirm(self, "Delete task", f"Delete \u201c{self.task['title']}\u201d?"):
            self.ctx.db.delete_task(self.task["id"])
            self.ctx.refresh()
            self.changed.emit()


# -------------------------------------------------------------------- heatmap
class Heatmap(QWidget):
    """Calendar heatmap of daily productivity."""

    day_clicked = Signal(str)

    def __init__(self, ctx, weeks: int = 18, cell: int = 14, gap: int = 4, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.weeks = weeks
        self.cell = cell
        self.gap = gap
        self._data: dict[str, float] = {}
        self._hover: tuple[int, int] | None = None
        self.setMouseTracking(True)
        self.setMinimumHeight(cell * 7 + gap * 6 + 26)
        self.reload()

    def reload(self) -> None:
        end = today()
        start = end - timedelta(days=(self.weeks - 1) * 7 + end.weekday())
        start -= timedelta(days=start.weekday())
        rows = self.ctx.db.stats_range(start, end)
        self._data = {r["stat_date"]: float(r["productivity"] or 0) for r in rows}
        self._start = start
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(self.weeks * (self.cell + self.gap) + 34,
                     self.cell * 7 + self.gap * 6 + 26)

    def _cell_rect(self, col: int, row: int) -> QRectF:
        return QRectF(30 + col * (self.cell + self.gap),
                      20 + row * (self.cell + self.gap), self.cell, self.cell)

    def mouseMoveEvent(self, event):  # noqa: N802
        pos = event.position()
        col = int((pos.x() - 30) // (self.cell + self.gap))
        row = int((pos.y() - 20) // (self.cell + self.gap))
        if 0 <= col < self.weeks and 0 <= row < 7:
            d = self._start + timedelta(days=col * 7 + row)
            if d <= today():
                value = self._data.get(d.isoformat(), 0.0)
                self.setToolTip(f"{d.strftime('%a %d %b %Y')} \u2014 {value:.0f}%")
                if self._hover != (col, row):
                    self._hover = (col, row)
                    self.update()
                return
        self._hover = None
        self.update()

    def mousePressEvent(self, event):  # noqa: N802
        if self._hover:
            col, row = self._hover
            d = self._start + timedelta(days=col * 7 + row)
            self.day_clicked.emit(d.isoformat())

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        t = tokens(self.ctx.theme, self.ctx.accent)
        accent = QColor(t.accent)

        font = QFont(self.font())
        font.setPixelSize(9)
        p.setFont(font)
        p.setPen(QColor(t.faint))
        for i, name in enumerate(["M", "W", "F"]):
            p.drawText(QRectF(2, 20 + (i * 2) * (self.cell + self.gap),
                              self.cell, self.cell),
                       Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                       WEEKDAYS[(i * 2)][:1] if False else ["M", "W", "F"][i])

        month_seen = set()
        for col in range(self.weeks):
            for row in range(7):
                d = self._start + timedelta(days=col * 7 + row)
                if d > today():
                    continue
                if row == 0 and d.month not in month_seen:
                    month_seen.add(d.month)
                    p.setPen(QColor(t.faint))
                    p.drawText(QRectF(30 + col * (self.cell + self.gap), 2, 46, 14),
                               Qt.AlignmentFlag.AlignLeft,
                               d.strftime("%b"))
                value = self._data.get(d.isoformat(), -1.0)
                if value < 0:
                    color = QColor(hex_to_rgba(t.text, 0.05))
                elif value <= 0:
                    color = QColor(hex_to_rgba(t.text, 0.09))
                else:
                    color = QColor(accent)
                    color.setAlphaF(0.22 + 0.78 * min(1.0, value / 100.0))
                if self._hover == (col, row):
                    color = QColor(t.text)
                    color.setAlphaF(0.55)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(color)
                p.drawRoundedRect(self._cell_rect(col, row), 3.5, 3.5)


# -------------------------------------------------------------------- toasts
class Toast(QFrame):
    def __init__(self, title: str, body: str, parent=None, accent: str = "#6c8cff"):
        super().__init__(parent)
        self.setObjectName("Toast")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(10)
        chip = QLabel()
        chip.setFixedSize(24, 24)
        chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
        chip.setStyleSheet(f"background: {hex_to_rgba(accent, 0.18)};"
                           f"border-radius: 8px;")
        chip.setPixmap(icons.icon("bell", accent, 14).pixmap(14, 14))
        lay.addWidget(chip)
        col = QVBoxLayout()
        col.setSpacing(1)
        col.addWidget(Label(title, "ToastTitle"))
        if body:
            col.addWidget(Label(body, "ToastBody", wrap=True))
        lay.addLayout(col, 1)
        close = icon_button("x", "#9aa3b8", "Dismiss", 12)
        close.clicked.connect(self.dismiss)
        lay.addWidget(close)
        self.setFixedWidth(320)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.dismiss)
        self._timer.start(5200)

    def show_at(self, x: int, y: int) -> None:
        self.move(x, y)
        self.show()
        self.raise_()
        fade_in(self, 180)

    def dismiss(self) -> None:
        self.hide()
        self.deleteLater()


# ------------------------------------------------------------------ sidebar
class NavButton(QPushButton):
    def __init__(self, text: str, icon_name: str, ctx, parent=None):
        super().__init__("  " + text, parent)
        self.setObjectName("NavButton")
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setIcon(icons.icon(icon_name, "#9aa3b8", 18))
        self.setIconSize(QSize(18, 18))
        self.setMinimumHeight(42)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self._icon_name = icon_name
        self.ctx = ctx

    def _paint_icon(self, color: str) -> None:
        self.setIcon(icons.icon(self._icon_name, color, 18))

    def enterEvent(self, event):  # noqa: N802
        if not self.isChecked():
            self._paint_icon(self.ctx.accent)
        super().enterEvent(event)

    def leaveEvent(self, event):  # noqa: N802
        if not self.isChecked():
            t = tokens(self.ctx.theme, self.ctx.accent)
            self._paint_icon(t.muted)
        super().leaveEvent(event)


class Sidebar(QWidget):
    navigate = Signal(int)
    toggle_theme = Signal()

    ITEMS = [
        ("Dashboard", "home"), ("My Habits", "check-square"), ("To-Do Tasks", "list"),
        ("Calendar", "calendar"), ("Daily Routine", "repeat"), ("Goals", "target"),
        ("Analytics", "chart"), ("Notes", "note"), ("Settings", "settings"),
    ]

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.setObjectName("Sidebar")
        self.setFixedWidth(228)
        t = tokens(ctx.theme, ctx.accent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 18, 14, 14)
        lay.setSpacing(6)

        brand = QHBoxLayout()
        brand.setSpacing(10)
        mark = QLabel()
        mark.setFixedSize(36, 36)
        mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mark.setStyleSheet(
            "background: qlineargradient(x1:0, y1:0, x2:1, y2:1,"
            f" stop:0 {ctx.accent}, stop:1 #8b5cf6); border-radius: 11px;")
        mark.setPixmap(icons.icon("spark", "#ffffff", 20).pixmap(20, 20))
        brand.addWidget(mark)
        col = QVBoxLayout()
        col.setSpacing(0)
        name = Label("Momentum", "SidebarBrand")
        name.setObjectName("SidebarBrand")
        tag = Label("Daily focus", "SidebarTagline")
        col.addWidget(name)
        col.addWidget(tag)
        brand.addLayout(col)
        brand.addStretch(1)
        lay.addLayout(brand)
        lay.addSpacing(18)

        self.buttons: list[NavButton] = []
        for i, (text, ic) in enumerate(self.ITEMS):
            btn = NavButton(text, ic, ctx)
            btn.clicked.connect(lambda _=False, idx=i: self.select(idx))
            lay.addWidget(btn)
            self.buttons.append(btn)

        lay.addStretch(1)
        theme_row = QHBoxLayout()
        self.theme_btn = QPushButton()
        self.theme_btn.setProperty("variant", "ghost")
        self.theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_btn.clicked.connect(self.toggle_theme.emit)
        self._style_theme_button()
        theme_row.addWidget(self.theme_btn, 1)
        lay.addLayout(theme_row)

        footer = Label("v1.0 \u00b7 offline first", "SidebarFooter")
        footer.setObjectName("SidebarFooter")
        lay.addWidget(footer)
        self.select(0, silent=True)
        self._t = t

    def _style_theme_button(self) -> None:
        dark = self.ctx.theme == "dark"
        self.theme_btn.setText("  Light mode" if dark else "  Dark mode")
        self.theme_btn.setIcon(icons.icon("sun" if dark else "moon",
                                          "#9aa3b8", 16))
        self.theme_btn.setIconSize(QSize(16, 16))

    def refresh_theme(self) -> None:
        self._style_theme_button()
        t = tokens(self.ctx.theme, self.ctx.accent)
        for btn in self.buttons:
            btn.setIcon(icons.icon(btn._icon_name,
                                   t.text if btn.isChecked() else t.muted, 18))

    def select(self, index: int, silent: bool = False) -> None:
        t = tokens(self.ctx.theme, self.ctx.accent)
        for i, btn in enumerate(self.buttons):
            btn.setChecked(i == index)
            btn.setIcon(icons.icon(btn._icon_name,
                                   t.accent if i == index else t.muted, 18))
        if not silent:
            self.navigate.emit(index)


def make_badge_chip(ic: str, color: str, size: int = 34) -> QLabel:
    chip = QLabel()
    chip.setFixedSize(size, size)
    chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
    chip.setStyleSheet(f"background: {hex_to_rgba(color, 0.16)};"
                       f"border-radius: {size // 3}px;")
    chip.setPixmap(icons.icon(ic, color, int(size * 0.55)).pixmap(
        int(size * 0.55), int(size * 0.55)))
    return chip
