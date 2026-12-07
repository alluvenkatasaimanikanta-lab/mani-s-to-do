"""Application-wide constants, paths and small helpers."""
from __future__ import annotations

import os
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

APP_NAME = "Momentum"
APP_TAGLINE = "Habit Tracker & Daily Planner"
APP_VERSION = "1.0.0"
ORG_NAME = "Momentum Labs"

IS_FROZEN = getattr(sys, "frozen", False)
BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
ASSETS_DIR = BASE_DIR / "assets"


def data_dir() -> Path:
    """Writable per-user data directory (never inside Program Files)."""
    root = os.environ.get("APPDATA") or str(Path.home())
    path = Path(root) / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


DATA_DIR = data_dir()
DB_PATH = DATA_DIR / "momentum.db"
BACKUP_DIR = DATA_DIR / "backups"
EXPORT_DIR = DATA_DIR / "exports"
LOG_PATH = DATA_DIR / "app.log"

for _p in (BACKUP_DIR, EXPORT_DIR):
    _p.mkdir(parents=True, exist_ok=True)

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
WEEKDAYS_FULL = ["Monday", "Tuesday", "Wednesday", "Thursday",
                 "Friday", "Saturday", "Sunday"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]

PRIORITIES = ["High", "Medium", "Low"]
PRIORITY_COLORS = {"High": "#ef4444", "Medium": "#f59e0b", "Low": "#3b82f6"}

ACCENTS = ["#6c8cff", "#8b5cf6", "#06b6d4", "#10b981",
           "#f59e0b", "#ef4444", "#ec4899", "#14b8a6"]

PERIODS = ["Morning", "Afternoon", "Evening", "Night"]

START_HINTS = {"Morning": "05:30", "Afternoon": "13:00",
               "Evening": "18:30", "Night": "21:30"}


def today() -> date:
    return date.today()


def iso(d: date | str | None) -> str:
    if d is None:
        return ""
    if isinstance(d, str):
        return d
    return d.isoformat()


def parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value).date()
    except (ValueError, TypeError):
        return None


def pretty_date(d: date | None) -> str:
    if d is None:
        return "\u2014"
    return f"{WEEKDAYS_FULL[d.weekday()]}, {MONTHS[d.month - 1]} {d.day}, {d.year}"


def short_date(d: date | None) -> str:
    if d is None:
        return "\u2014"
    return f"{MONTHS[d.month - 1][:3]} {d.day}"


def week_start(d: date) -> date:
    return d - timedelta(days=d.weekday())


def daterange(start: date, end: date):
    cur = start
    while cur <= end:
        yield cur
        cur += timedelta(days=1)


def human_delta(d: date | None, ref: date | None = None) -> str:
    if d is None:
        return "No deadline"
    ref = ref or today()
    delta = (d - ref).days
    if delta == 0:
        return "Today"
    if delta == 1:
        return "Tomorrow"
    if delta == -1:
        return "Yesterday"
    if delta < 0:
        return f"{abs(delta)} days overdue"
    if delta < 7:
        return f"In {delta} days"
    return short_date(d)


def plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")
