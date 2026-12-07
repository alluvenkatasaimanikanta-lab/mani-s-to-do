"""Design tokens, Qt stylesheets and chart palettes for light and dark themes."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Tokens:
    bg: str
    surface: str
    surface_alt: str
    surface_hover: str
    border: str
    text: str
    muted: str
    faint: str
    accent: str
    success: str
    warning: str
    danger: str
    sidebar: str
    shadow: str
    is_dark: bool


DARK = {
    "bg": "#0d1017",
    "surface": "#151a24",
    "surface_alt": "#1b2130",
    "surface_hover": "#222a3b",
    "border": "#252d3d",
    "text": "#eef2fb",
    "muted": "#9aa3b8",
    "faint": "#5d6579",
    "accent": "#6c8cff",
    "success": "#22c55e",
    "warning": "#f5a524",
    "danger": "#f04d5e",
    "sidebar": "#101520",
    "shadow": "rgba(0, 0, 0, 90)",
}

LIGHT = {
    "bg": "#f2f4fa",
    "surface": "#ffffff",
    "surface_alt": "#eef1f8",
    "surface_hover": "#e6ebf5",
    "border": "#dde3ee",
    "text": "#141a26",
    "muted": "#5f6a80",
    "faint": "#98a1b3",
    "accent": "#4f6ef7",
    "success": "#149c52",
    "warning": "#c47a06",
    "danger": "#d92b40",
    "sidebar": "#ffffff",
    "shadow": "rgba(24, 34, 56, 32)",
}


def tokens(theme: str, accent: str | None = None) -> Tokens:
    base = dict(DARK if theme == "dark" else LIGHT)
    if accent:
        base["accent"] = accent
    return Tokens(**{**base, "is_dark": theme == "dark"})


def hex_to_rgba(color: str, alpha: float) -> str:
    color = color.lstrip("#")
    if len(color) == 3:
        color = "".join(c * 2 for c in color)
    r, g, b = (int(color[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r}, {g}, {b}, {int(max(0, min(1, alpha)) * 255)})"


def mix(c1: str, c2: str, ratio: float) -> str:
    a = c1.lstrip("#")
    b = c2.lstrip("#")
    out = []
    for i in (0, 2, 4):
        v1, v2 = int(a[i:i + 2], 16), int(b[i:i + 2], 16)
        out.append(round(v1 + (v2 - v1) * ratio))
    return "#%02x%02x%02x" % tuple(out)


def accent_scale(accent: str) -> dict[str, str]:
    """One hue, several strengths: tints and shades of the chosen accent."""
    return {
        "base": accent,
        "bright": mix(accent, "#ffffff", 0.18),
        "light": mix(accent, "#ffffff", 0.32),
        "soft": mix(accent, "#ffffff", 0.48),
        "deep": mix(accent, "#000000", 0.18),
        "ink": mix(accent, "#000000", 0.32),
    }


def build_stylesheet(theme: str, accent: str) -> str:
    t = tokens(theme, accent)
    accent_soft = hex_to_rgba(t.accent, 0.16)
    accent_soft2 = hex_to_rgba(t.accent, 0.28)
    danger_soft = hex_to_rgba(t.danger, 0.14)
    success_soft = hex_to_rgba(t.success, 0.14)
    warning_soft = hex_to_rgba(t.warning, 0.14)
    return f"""
* {{
    font-family: "Segoe UI Variable Display", "Segoe UI", "Inter", sans-serif;
    font-size: 13px;
    outline: none;
}}
QWidget {{
    color: {t.text};
    background: transparent;
}}
QMainWindow, QDialog, #Root {{
    background: {t.bg};
}}
QToolTip {{
    background: {t.surface_alt};
    color: {t.text};
    border: 1px solid {t.border};
    border-radius: 8px;
    padding: 6px 9px;
}}

/* ---------------------------------------------------------------- sidebar */
#Sidebar {{
    background: {t.sidebar};
    border-right: 1px solid {t.border};
}}
#SidebarBrand {{
    font-size: 17px;
    font-weight: 700;
    letter-spacing: 0.3px;
}}
#SidebarTagline {{
    color: {t.faint};
    font-size: 11px;
}}
#NavButton {{
    background: transparent;
    border: none;
    border-radius: 10px;
    padding: 10px 12px;
    text-align: left;
    color: {t.muted};
    font-size: 13.5px;
    font-weight: 500;
}}
#NavButton:hover {{
    background: {accent_soft};
    color: {t.text};
}}
#NavButton:checked {{
    background: {accent_soft};
    color: {t.text};
    font-weight: 600;
}}
#NavButton:checked:hover {{
    background: {accent_soft2};
}}
#SidebarFooter {{
    color: {t.faint};
    font-size: 11px;
}}

/* ------------------------------------------------------------------ cards */
#Card {{
    background: {t.surface};
    border: 1px solid {t.border};
    border-radius: 16px;
}}
#Card:hover {{
    border: 1px solid {mix(t.border, t.accent, 0.5)};
    background: {mix(t.surface, t.accent, 0.035)};
}}
#Card[role="row"] {{
    background: {t.surface};
}}
#Card[role="row"]:hover {{
    border: 1px solid {hex_to_rgba(t.accent, 0.55)};
    background: {mix(t.surface, t.accent, 0.055)};
}}
#CardFlat {{
    background: {t.surface_alt};
    border: 1px solid transparent;
    border-radius: 13px;
}}
#CardTitle {{
    font-size: 14px;
    font-weight: 600;
}}
#CardSubtitle {{
    color: {t.muted};
    font-size: 12px;
}}
#StatValue {{
    font-size: 26px;
    font-weight: 700;
}}
#StatLabel {{
    color: {t.muted};
    font-size: 12px;
    font-weight: 500;
}}
#PageTitle {{
    font-size: 26px;
    font-weight: 700;
}}
#PageSubtitle {{
    color: {t.muted};
    font-size: 13px;
}}
#SectionTitle {{
    font-size: 15px;
    font-weight: 600;
}}
#Muted {{
    color: {t.muted};
}}
#Faint {{
    color: {t.faint};
    font-size: 11.5px;
}}
#H1 {{ font-size: 22px; font-weight: 700; }}
#H2 {{ font-size: 17px; font-weight: 650; }}

/* --------------------------------------------------------------- buttons */
QPushButton {{
    background: {t.surface_alt};
    color: {t.text};
    border: 1px solid {t.border};
    border-radius: 10px;
    padding: 8px 14px;
    font-weight: 500;
}}
QPushButton:hover {{
    background: {t.surface_hover};
    border-color: {mix(t.border, t.accent, 0.4)};
}}
QPushButton:pressed {{
    background: {mix(t.surface_alt, t.text, 0.08)};
}}
QPushButton:disabled {{
    color: {t.faint};
    background: {t.surface};
    border-color: {t.border};
}}
QPushButton[variant="primary"] {{
    background: {t.accent};
    color: #ffffff;
    border: 1px solid {t.accent};
    font-weight: 600;
}}
QPushButton[variant="primary"]:hover {{
    background: {mix(t.accent, "#ffffff", 0.12)};
}}
QPushButton[variant="ghost"] {{
    background: transparent;
    border: 1px solid transparent;
    color: {t.muted};
}}
QPushButton[variant="ghost"]:hover {{
    background: {accent_soft};
    color: {t.text};
}}
QPushButton[variant="ghost"]:pressed {{
    background: {accent_soft2};
}}
QPushButton[hoverAction="true"] {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 5px;
}}
QPushButton[hoverAction="true"]:hover {{
    background: {accent_soft};
    border-color: {hex_to_rgba(t.accent, 0.35)};
}}
QPushButton[hoverAction="true"]:pressed {{
    background: {accent_soft2};
}}
QPushButton[variant="danger"] {{
    background: {danger_soft};
    color: {t.danger};
    border: 1px solid {hex_to_rgba(t.danger, 0.32)};
}}
QPushButton[variant="danger"]:hover {{
    background: {hex_to_rgba(t.danger, 0.24)};
}}
QPushButton[variant="success"] {{
    background: {success_soft};
    color: {t.success};
    border: 1px solid {hex_to_rgba(t.success, 0.32)};
}}
QPushButton[variant="chip"] {{
    background: transparent;
    border: 1px solid {t.border};
    border-radius: 14px;
    padding: 5px 12px;
    color: {t.muted};
    font-size: 12px;
}}
QPushButton[variant="chip"]:hover {{
    background: {accent_soft};
    border-color: {hex_to_rgba(t.accent, 0.45)};
    color: {t.text};
}}
QPushButton[variant="chip"]:checked {{
    background: {accent_soft2};
    border-color: {hex_to_rgba(t.accent, 0.6)};
    color: {t.text};
    font-weight: 600;
}}
QPushButton[iconOnly="true"] {{
    padding: 6px;
    border-radius: 9px;
    background: transparent;
    border: 1px solid transparent;
}}
QPushButton[iconOnly="true"]:hover {{
    background: {t.surface_alt};
    border-color: {t.border};
}}
QToolButton {{
    background: transparent;
    border: none;
    border-radius: 8px;
    padding: 6px;
    color: {t.muted};
}}
QToolButton:hover {{
    background: {t.surface_alt};
    color: {t.text};
}}

/* ---------------------------------------------------------------- inputs */
QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox,
QDateEdit, QTimeEdit, QComboBox {{
    background: {t.surface_alt};
    border: 1px solid {t.border};
    border-radius: 10px;
    padding: 8px 10px;
    color: {t.text};
    selection-background-color: {accent_soft2};
    selection-color: {t.text};
}}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QSpinBox:focus,
QDoubleSpinBox:focus, QDateEdit:focus, QTimeEdit:focus, QComboBox:focus {{
    border: 1px solid {t.accent};
    background: {t.surface};
}}
QLineEdit:disabled, QComboBox:disabled {{
    color: {t.faint};
}}
QComboBox::drop-down {{
    border: none;
    width: 26px;
}}
QComboBox::down-arrow {{
    image: none;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid {t.muted};
    margin-right: 10px;
}}
QComboBox QAbstractItemView {{
    background: {t.surface_alt};
    border: 1px solid {t.border};
    border-radius: 10px;
    padding: 4px;
    selection-background-color: {accent_soft2};
    color: {t.text};
}}
QSpinBox::up-button, QSpinBox::down-button {{
    background: transparent;
    border: none;
    width: 16px;
}}
QDateEdit::drop-down, QTimeEdit::drop-down {{
    border: none;
    width: 24px;
}}
QDateEdit::down-arrow, QTimeEdit::down-arrow {{
    image: none;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid {t.muted};
}}
QCheckBox, QRadioButton {{
    spacing: 8px;
    color: {t.text};
}}
QCheckBox::indicator, QRadioButton::indicator {{
    width: 17px;
    height: 17px;
    border-radius: 5px;
    border: 1.5px solid {t.border};
    background: {t.surface_alt};
}}
QCheckBox::indicator:hover {{
    border-color: {t.accent};
}}
QCheckBox::indicator:checked {{
    background: {t.accent};
    border-color: {t.accent};
    image: url(check.png);
}}
QRadioButton::indicator {{
    border-radius: 9px;
}}
QRadioButton::indicator:checked {{
    background: {t.accent};
    border: 4px solid {t.surface_alt};
}}
QSlider::groove:horizontal {{
    height: 5px;
    background: {t.surface_alt};
    border-radius: 3px;
}}
QSlider::sub-page:horizontal {{
    background: {t.accent};
    border-radius: 3px;
}}
QSlider::handle:horizontal {{
    background: #ffffff;
    border: 2px solid {t.accent};
    width: 14px;
    height: 14px;
    margin: -6px 0;
    border-radius: 9px;
}}

/* ----------------------------------------------------------------- tables */
QTableWidget, QTreeWidget, QListWidget {{
    background: transparent;
    border: none;
    gridline-color: transparent;
    color: {t.text};
}}
QTableWidget::item {{
    padding: 8px;
    border-bottom: 1px solid {t.border};
}}
QTableWidget::item:selected {{
    background: {accent_soft};
    color: {t.text};
}}
QHeaderView::section {{
    background: transparent;
    color: {t.muted};
    border: none;
    border-bottom: 1px solid {t.border};
    padding: 8px;
    font-size: 11.5px;
    font-weight: 600;
}}
QListWidget::item {{
    padding: 6px;
    border-radius: 8px;
}}
QListWidget::item:selected {{
    background: {accent_soft};
    color: {t.text};
}}

/* ------------------------------------------------------------- scrollbars */
QScrollArea {{
    border: none;
    background: transparent;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 12px;
    margin: 2px 2px 2px 0;
}}
QScrollBar::handle:vertical {{
    background: {mix(t.surface_alt, t.text, 0.2)};
    border-radius: 5px;
    min-height: 42px;
    margin: 0 4px;
}}
QScrollBar::handle:vertical:hover {{
    background: {hex_to_rgba(t.accent, 0.65)};
    margin: 0 3px;
}}
QScrollBar::handle:vertical:pressed {{
    background: {t.accent};
    margin: 0 3px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    height: 0;
    background: none;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
    margin: 2px 4px;
}}
QScrollBar::handle:horizontal {{
    background: {mix(t.surface_alt, t.text, 0.18)};
    border-radius: 5px;
    min-width: 30px;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
    width: 0;
    background: none;
}}

/* ---------------------------------------------------------------- progress */
QProgressBar {{
    background: {t.surface_alt};
    border: none;
    border-radius: 7px;
    height: 12px;
    text-align: center;
    color: transparent;
}}
QProgressBar::chunk {{
    background: {t.accent};
    border-radius: 7px;
}}

/* ------------------------------------------------------------------ misc */
QTabWidget::pane {{
    border: none;
}}
QTabBar::tab {{
    background: transparent;
    color: {t.muted};
    padding: 8px 16px;
    border-radius: 9px;
    margin-right: 4px;
}}
QTabBar::tab:selected {{
    background: {accent_soft};
    color: {t.text};
    font-weight: 600;
}}
QTabBar::tab:hover {{
    color: {t.text};
}}
QMenu {{
    background: {t.surface_alt};
    border: 1px solid {t.border};
    border-radius: 10px;
    padding: 6px;
}}
QMenu::item {{
    padding: 7px 22px 7px 12px;
    border-radius: 7px;
}}
QMenu::item:selected {{
    background: {accent_soft2};
}}
QMenu::separator {{
    height: 1px;
    background: {t.border};
    margin: 5px 8px;
}}
QCalendarWidget QWidget {{
    alternate-background-color: {t.surface};
}}
QCalendarWidget QAbstractItemView:enabled {{
    background: {t.surface};
    color: {t.text};
    selection-background-color: {t.accent};
    selection-color: #ffffff;
    border: none;
}}
QCalendarWidget QToolButton {{
    color: {t.text};
    background: transparent;
}}
QCalendarWidget QMenu {{
    background: {t.surface_alt};
}}
QCalendarWidget QSpinBox {{
    background: {t.surface_alt};
    color: {t.text};
}}
QFrame[role="divider"] {{
    background: {t.border};
    max-height: 1px;
    border: none;
}}
QScrollArea > QWidget > QWidget {{
    background: transparent;
}}
QDialog#Modal {{
    background: {t.bg};
    border: 1px solid {t.border};
    border-radius: 18px;
}}
#DialogHeader {{
    background: {t.surface};
    border-bottom: 1px solid {t.border};
    border-top-left-radius: 18px;
    border-top-right-radius: 18px;
}}
#DialogFooter {{
    background: {t.surface};
    border-top: 1px solid {t.border};
    border-bottom-left-radius: 18px;
    border-bottom-right-radius: 18px;
}}
#DialogTitle {{
    font-size: 17px;
    font-weight: 650;
}}
#Toast {{
    background: {t.surface_alt};
    border: 1px solid {mix(t.border, t.accent, 0.4)};
    border-radius: 12px;
}}
#ToastTitle {{
    font-weight: 600;
    font-size: 13px;
}}
#ToastBody {{
    color: {t.muted};
    font-size: 12px;
}}
#BadgePill {{
    background: {accent_soft};
    color: {t.accent};
    border-radius: 9px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 600;
}}
#WarnPill {{
    background: {warning_soft};
    color: {t.warning};
    border-radius: 9px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 600;
}}
#DangerPill {{
    background: {danger_soft};
    color: {t.danger};
    border-radius: 9px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 600;
}}
#SuccessPill {{
    background: {success_soft};
    color: {t.success};
    border-radius: 9px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 600;
}}
QToolTip {{
    font-size: 12px;
}}
"""


def chart_palette(theme: str, accent: str) -> dict:
    t = tokens(theme, accent)
    return {
        "figure": "none",
        "text": t.muted,
        "grid": mix(t.surface, t.text, 0.16 if t.is_dark else 0.13),
        "accent": t.accent,
        "success": t.success,
        "warning": t.warning,
        "danger": t.danger,
        "muted": t.faint,
        "is_dark": t.is_dark,
        "surface": t.surface,
        "text_strong": t.text,
    }
