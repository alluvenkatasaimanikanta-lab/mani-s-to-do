"""Shared page scaffolding."""
from __future__ import annotations

from PySide6.QtCore import (QAbstractAnimation, QEasingCurve, QPropertyAnimation,
                            QTimer, Qt)
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QScrollArea, QSizePolicy,
                               QVBoxLayout, QWidget)

from ..widgets import PageHeader


def clear_layout(layout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.setParent(None)
            widget.deleteLater()
        elif item.layout() is not None:
            clear_layout(item.layout())
            item.layout().deleteLater()


class SmoothScrollArea(QScrollArea):
    """Scroll area with eased wheel scrolling and no layout jitter."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._anim = QPropertyAnimation(self.verticalScrollBar(), b"value", self)
        self._anim.setDuration(170)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def wheelEvent(self, event):  # noqa: N802
        bar = self.verticalScrollBar()
        if bar.maximum() <= bar.minimum():
            event.ignore()
            return
        delta = event.angleDelta().y() or event.pixelDelta().y()
        if not delta:
            event.ignore()
            return
        running = self._anim.state() == QAbstractAnimation.State.Running
        current = self._anim.currentValue() if running else bar.value()
        # one wheel notch (120) moves ~84px, and rapid notches accumulate
        target = current - delta * 0.7
        target = max(bar.minimum(), min(bar.maximum(), target))
        self._anim.stop()
        self._anim.setStartValue(bar.value())
        self._anim.setEndValue(int(target))
        self._anim.start()
        event.accept()

    def scroll_to(self, value: int) -> None:
        self._anim.stop()
        bar = self.verticalScrollBar()
        bar.setValue(max(bar.minimum(), min(bar.maximum(), int(value))))


class BasePage(QWidget):
    """A page with a fixed header and a scrollable body."""

    def __init__(self, ctx, title: str, subtitle: str = "", scroll: bool = True,
                 spacing: int = 16):
        super().__init__()
        self.ctx = ctx
        self.db = ctx.db
        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 22, 28, 18)
        outer.setSpacing(16)

        self.header = PageHeader(title, subtitle)
        outer.addWidget(self.header)

        holder = QWidget()
        holder.setSizePolicy(QSizePolicy.Policy.Expanding,
                             QSizePolicy.Policy.Preferred)
        self.body = QVBoxLayout(holder)
        self.body.setContentsMargins(0, 0, 6, 12)
        self.body.setSpacing(spacing)
        if scroll:
            area = SmoothScrollArea()
            area.setStyleSheet("background: transparent;")
            area.setWidget(holder)
            outer.addWidget(area, 1)
            self._area = area
        else:
            outer.addWidget(holder, 1)
            self._area = None

        # pages override refresh(); this wrapper keeps the scroll position so a
        # habit toggle does not throw the user back to the top of the page.
        ctx.data_changed.connect(self._on_data_changed)

    # ------------------------------------------------------------- helpers
    def refresh(self) -> None:  # overridden by pages
        pass

    def _on_data_changed(self) -> None:
        value = self.scroll_value()
        self.refresh()
        self.restore_scroll(value)

    def scroll_value(self) -> int:
        return self._area.verticalScrollBar().value() if self._area else 0

    def restore_scroll(self, value: int) -> None:
        if self._area and value > 0:
            QTimer.singleShot(0, lambda: self._area.scroll_to(value))

    def rebuild(self) -> None:
        """Run build() and keep the current scroll offset."""
        value = self.scroll_value()
        self.build()  # type: ignore[attr-defined]
        self.restore_scroll(value)

    def row(self, *widgets, spacing: int = 16, stretch_first: bool = False) -> QHBoxLayout:
        box = QHBoxLayout()
        box.setSpacing(spacing)
        for widget in widgets:
            if isinstance(widget, (int, float)):
                box.addStretch(int(widget))
            else:
                box.addWidget(widget, 1 if stretch_first else 0)
        return box

    def add(self, widget: QWidget) -> QWidget:
        self.body.addWidget(widget)
        return widget

    def set_header_action(self, widget: QWidget) -> QWidget:
        """Add the page's header actions, replacing any from a previous build."""
        old = getattr(self, "_header_action", None)
        if old is not None:
            self.header.row.removeWidget(old)
            old.setParent(None)
            old.deleteLater()
        self._header_action = widget
        self.header.row.addWidget(widget)
        return widget
