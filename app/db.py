"""SQLite persistence layer for Momentum.

Every screen reads from here and every write commits immediately, so data
survives restarts and crashes.
"""
from __future__ import annotations

import sqlite3
import threading
from datetime import date, datetime, timedelta
from typing import Any, Iterable

from .config import DB_PATH, iso, today

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS categories (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    name  TEXT NOT NULL,
    color TEXT NOT NULL DEFAULT '#6c8cff',
    type  TEXT NOT NULL DEFAULT 'habit'
);

CREATE TABLE IF NOT EXISTS goals (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    title        TEXT NOT NULL,
    description  TEXT DEFAULT '',
    category     TEXT DEFAULT '',
    target_value REAL DEFAULT 100,
    current_value REAL DEFAULT 0,
    unit         TEXT DEFAULT '%',
    target_date  TEXT,
    status       TEXT NOT NULL DEFAULT 'active',
    color        TEXT NOT NULL DEFAULT '#8b5cf6',
    created_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS habits (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    description   TEXT DEFAULT '',
    category_id   INTEGER REFERENCES categories(id) ON DELETE SET NULL,
    schedule_type TEXT NOT NULL DEFAULT 'daily',
    schedule_days TEXT NOT NULL DEFAULT '1,2,3,4,5,6,7',
    interval_days INTEGER NOT NULL DEFAULT 2,
    anchor_date   TEXT,
    target_value  INTEGER NOT NULL DEFAULT 1,
    target_unit   TEXT DEFAULT 'times',
    color         TEXT NOT NULL DEFAULT '#6c8cff',
    icon          TEXT NOT NULL DEFAULT 'spark',
    reminder_time TEXT DEFAULT '',
    status        TEXT NOT NULL DEFAULT 'active',
    goal_id       INTEGER,
    sort_order    INTEGER NOT NULL DEFAULT 0,
    created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS habit_logs (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    habit_id   INTEGER NOT NULL REFERENCES habits(id) ON DELETE CASCADE,
    log_date   TEXT NOT NULL,
    status     TEXT NOT NULL DEFAULT 'done',
    value      INTEGER NOT NULL DEFAULT 1,
    note       TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    UNIQUE(habit_id, log_date)
);
CREATE INDEX IF NOT EXISTS idx_habit_logs_date ON habit_logs(log_date);

CREATE TABLE IF NOT EXISTS habit_streaks (
    habit_id       INTEGER PRIMARY KEY REFERENCES habits(id) ON DELETE CASCADE,
    current_streak INTEGER NOT NULL DEFAULT 0,
    longest_streak INTEGER NOT NULL DEFAULT 0,
    total_success  INTEGER NOT NULL DEFAULT 0,
    best_date      TEXT,
    updated_at     TEXT
);

CREATE TABLE IF NOT EXISTS tasks (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    title        TEXT NOT NULL,
    description  TEXT DEFAULT '',
    category_id  INTEGER REFERENCES categories(id) ON DELETE SET NULL,
    priority     TEXT NOT NULL DEFAULT 'Medium',
    due_date     TEXT,
    due_time     TEXT DEFAULT '',
    recurring    TEXT NOT NULL DEFAULT 'none',
    completed    INTEGER NOT NULL DEFAULT 0,
    completed_at TEXT,
    goal_id      INTEGER,
    created_at   TEXT NOT NULL,
    sort_order   INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_tasks_due ON tasks(due_date);

CREATE TABLE IF NOT EXISTS subtasks (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id    INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
    title      TEXT NOT NULL,
    done       INTEGER NOT NULL DEFAULT 0,
    sort_order INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS routines (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    period        TEXT NOT NULL,
    reminder_time TEXT DEFAULT '',
    sort_order    INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS routine_items (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    routine_id    INTEGER NOT NULL REFERENCES routines(id) ON DELETE CASCADE,
    title         TEXT NOT NULL,
    reminder_time TEXT DEFAULT '',
    sort_order    INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS routine_logs (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id  INTEGER NOT NULL REFERENCES routine_items(id) ON DELETE CASCADE,
    log_date TEXT NOT NULL,
    done     INTEGER NOT NULL DEFAULT 0,
    UNIQUE(item_id, log_date)
);

CREATE TABLE IF NOT EXISTS reminders (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    title      TEXT NOT NULL,
    message    TEXT DEFAULT '',
    time       TEXT NOT NULL,
    repeat     TEXT NOT NULL DEFAULT 'daily',
    weekday    INTEGER NOT NULL DEFAULT 0,
    enabled    INTEGER NOT NULL DEFAULT 1,
    last_fired TEXT
);

CREATE TABLE IF NOT EXISTS reminder_fires (
    key      TEXT PRIMARY KEY,
    fired_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notes (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    note_date    TEXT NOT NULL UNIQUE,
    journal      TEXT DEFAULT '',
    achievements TEXT DEFAULT '',
    plans        TEXT DEFAULT '',
    mood         TEXT DEFAULT '',
    updated_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS daily_stats (
    stat_date      TEXT PRIMARY KEY,
    habits_done    INTEGER NOT NULL DEFAULT 0,
    habits_total   INTEGER NOT NULL DEFAULT 0,
    tasks_done     INTEGER NOT NULL DEFAULT 0,
    tasks_total    INTEGER NOT NULL DEFAULT 0,
    routines_done  INTEGER NOT NULL DEFAULT 0,
    routines_total INTEGER NOT NULL DEFAULT 0,
    points         INTEGER NOT NULL DEFAULT 0,
    productivity   REAL NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS achievements (
    key         TEXT PRIMARY KEY,
    title       TEXT NOT NULL,
    description TEXT NOT NULL,
    icon        TEXT NOT NULL DEFAULT 'badge',
    earned_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS goal_habits (
    goal_id  INTEGER NOT NULL,
    habit_id INTEGER NOT NULL,
    PRIMARY KEY (goal_id, habit_id)
);
"""

DEFAULT_SETTINGS = {
    "theme": "dark",
    "accent": "#6c8cff",
    "notifications": "1",
    "notify_habits": "1",
    "notify_tasks": "1",
    "notify_routines": "1",
    "notify_sound": "1",
    "start_with_windows": "0",
    "close_to_tray": "1",
    "reminder_lead_minutes": "30",
    "week_start": "monday",
    "user_name": "",
    "seeded": "0",
}


class Database:
    """Thread-safe wrapper around a single SQLite connection."""

    def __init__(self, path: DB_PATH | str | None = None):
        self.path = str(path or DB_PATH)
        self._lock = threading.RLock()
        self.conn = sqlite3.connect(self.path, check_same_thread=False, timeout=8.0)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA busy_timeout = 8000")
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.execute("PRAGMA journal_mode = WAL")
        self.conn.execute("PRAGMA synchronous = FULL")
        with self._lock:
            self.conn.executescript(SCHEMA)
            for key, value in DEFAULT_SETTINGS.items():
                self.conn.execute(
                    "INSERT OR IGNORE INTO settings(key, value) VALUES (?, ?)",
                    (key, value))
            self.conn.commit()

    # ------------------------------------------------------------------ core
    def q(self, sql: str, params: Iterable[Any] = ()) -> list[sqlite3.Row]:
        with self._lock:
            return list(self.conn.execute(sql, tuple(params)))

    def one(self, sql: str, params: Iterable[Any] = ()) -> sqlite3.Row | None:
        with self._lock:
            return self.conn.execute(sql, tuple(params)).fetchone()

    def scalar(self, sql: str, params: Iterable[Any] = (), default: Any = 0) -> Any:
        row = self.one(sql, params)
        if row is None or row[0] is None:
            return default
        return row[0]

    def execute(self, sql: str, params: Iterable[Any] = ()) -> int:
        with self._lock:
            cur = self.conn.execute(sql, tuple(params))
            self.conn.commit()
            return cur.lastrowid or cur.rowcount

    def executemany(self, sql: str, rows: Iterable[Iterable[Any]]) -> None:
        with self._lock:
            self.conn.executemany(sql, [tuple(r) for r in rows])
            self.conn.commit()

    def close(self) -> None:
        with self._lock:
            try:
                self.conn.commit()
            finally:
                self.conn.close()

    # -------------------------------------------------------------- settings
    def get_setting(self, key: str, default: str = "") -> str:
        row = self.one("SELECT value FROM settings WHERE key = ?", (key,))
        return row["value"] if row else default

    def set_setting(self, key: str, value: Any) -> None:
        self.execute(
            "INSERT INTO settings(key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, str(value)))

    def get_bool(self, key: str, default: bool = False) -> bool:
        return self.get_setting(key, "1" if default else "0") == "1"

    # ------------------------------------------------------------ categories
    def categories(self, kind: str | None = None) -> list[sqlite3.Row]:
        if kind:
            return self.q("SELECT * FROM categories WHERE type = ? ORDER BY name", (kind,))
        return self.q("SELECT * FROM categories ORDER BY name")

    def add_category(self, name: str, color: str, kind: str) -> int:
        existing = self.one(
            "SELECT id FROM categories WHERE lower(name) = lower(?) AND type = ?",
            (name, kind))
        if existing:
            return existing["id"]
        return self.execute(
            "INSERT INTO categories(name, color, type) VALUES (?, ?, ?)",
            (name, color, kind))

    def delete_category(self, cat_id: int) -> None:
        self.execute("DELETE FROM categories WHERE id = ?", (cat_id,))

    def category_name(self, cat_id: int | None) -> str:
        if not cat_id:
            return "Uncategorised"
        row = self.one("SELECT name FROM categories WHERE id = ?", (cat_id,))
        return row["name"] if row else "Uncategorised"

    # ---------------------------------------------------------------- habits
    def habits(self, include_archived: bool = False) -> list[sqlite3.Row]:
        sql = ("SELECT h.*, c.name AS category_name, c.color AS category_color, "
               "COALESCE(s.current_streak, 0) AS current_streak, "
               "COALESCE(s.longest_streak, 0) AS longest_streak, "
               "COALESCE(s.total_success, 0) AS total_success "
               "FROM habits h "
               "LEFT JOIN categories c ON c.id = h.category_id "
               "LEFT JOIN habit_streaks s ON s.habit_id = h.id ")
        if not include_archived:
            sql += "WHERE h.status != 'archived' "
        sql += "ORDER BY h.sort_order, h.id"
        return self.q(sql)

    def habit(self, habit_id: int) -> sqlite3.Row | None:
        return self.one("SELECT * FROM habits WHERE id = ?", (habit_id,))

    def add_habit(self, data: dict) -> int:
        payload = {
            "name": data.get("name", "New habit"),
            "description": data.get("description", ""),
            "category_id": data.get("category_id"),
            "schedule_type": data.get("schedule_type", "daily"),
            "schedule_days": data.get("schedule_days", "1,2,3,4,5,6,7"),
            "interval_days": data.get("interval_days", 2),
            "anchor_date": data.get("anchor_date") or today().isoformat(),
            "target_value": data.get("target_value", 1),
            "target_unit": data.get("target_unit", "times"),
            "color": data.get("color", "#6c8cff"),
            "icon": data.get("icon", "spark"),
            "reminder_time": data.get("reminder_time", ""),
            "status": data.get("status", "active"),
            "goal_id": data.get("goal_id"),
            "created_at": datetime.now().isoformat(timespec="seconds"),
        }
        cols = ", ".join(payload)
        marks = ", ".join("?" for _ in payload)
        hid = self.execute(f"INSERT INTO habits({cols}) VALUES ({marks})",
                           payload.values())
        self.execute("INSERT OR IGNORE INTO habit_streaks(habit_id) VALUES (?)", (hid,))
        self.recalc_streak(hid)
        return hid

    def update_habit(self, habit_id: int, data: dict) -> None:
        allowed = {"name", "description", "category_id", "schedule_type",
                   "schedule_days", "interval_days", "anchor_date",
                   "target_value", "target_unit", "color", "icon",
                   "reminder_time", "status", "goal_id", "sort_order"}
        fields = {k: v for k, v in data.items() if k in allowed}
        if not fields:
            return
        assignments = ", ".join(f"{k} = ?" for k in fields)
        self.execute(f"UPDATE habits SET {assignments} WHERE id = ?",
                     list(fields.values()) + [habit_id])
        self.recalc_streak(habit_id)

    def delete_habit(self, habit_id: int) -> None:
        self.execute("DELETE FROM habit_logs WHERE habit_id = ?", (habit_id,))
        self.execute("DELETE FROM habit_streaks WHERE habit_id = ?", (habit_id,))
        self.execute("DELETE FROM goal_habits WHERE habit_id = ?", (habit_id,))
        self.execute("DELETE FROM habits WHERE id = ?", (habit_id,))

    def set_habit_status(self, habit_id: int, status: str) -> None:
        self.execute("UPDATE habits SET status = ? WHERE id = ?", (status, habit_id))
        self.recalc_streak(habit_id)

    def habit_log(self, habit_id: int, log_date: str) -> sqlite3.Row | None:
        return self.one("SELECT * FROM habit_logs WHERE habit_id = ? AND log_date = ?",
                        (habit_id, log_date))

    def set_habit_log(self, habit_id: int, log_date: str,
                      status: str | None, value: int = 1, note: str = "") -> None:
        """status None removes the record; otherwise upserts (one row per day)."""
        with self._lock:
            if status is None:
                self.conn.execute(
                    "DELETE FROM habit_logs WHERE habit_id = ? AND log_date = ?",
                    (habit_id, log_date))
            else:
                self.conn.execute(
                    "INSERT INTO habit_logs(habit_id, log_date, status, value, note, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?) "
                    "ON CONFLICT(habit_id, log_date) DO UPDATE SET "
                    "status = excluded.status, value = excluded.value, note = excluded.note",
                    (habit_id, log_date, status, value, note,
                     datetime.now().isoformat(timespec="seconds")))
            self.conn.commit()
        self.recalc_streak(habit_id)
        self.refresh_daily_stats(log_date)

    def logs_for_date(self, log_date: str) -> dict[int, sqlite3.Row]:
        return {r["habit_id"]: r for r in
                self.q("SELECT * FROM habit_logs WHERE log_date = ?", (log_date,))}

    def habit_history(self, habit_id: int, start: date | None = None,
                      end: date | None = None) -> dict[str, str]:
        sql = "SELECT log_date, status FROM habit_logs WHERE habit_id = ?"
        params: list[Any] = [habit_id]
        if start:
            sql += " AND log_date >= ?"
            params.append(iso(start))
        if end:
            sql += " AND log_date <= ?"
            params.append(iso(end))
        return {r["log_date"]: r["status"] for r in self.q(sql, params)}

    # --------------------------------------------------------------- streaks
    def save_streak(self, habit_id: int, current: int, longest: int,
                    total: int, best_date: str | None) -> None:
        self.execute(
            "INSERT INTO habit_streaks(habit_id, current_streak, longest_streak, "
            "total_success, best_date, updated_at) VALUES (?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(habit_id) DO UPDATE SET current_streak = excluded.current_streak, "
            "longest_streak = excluded.longest_streak, total_success = excluded.total_success, "
            "best_date = excluded.best_date, updated_at = excluded.updated_at",
            (habit_id, current, longest, total, best_date,
             datetime.now().isoformat(timespec="seconds")))

    def streak_row(self, habit_id: int) -> sqlite3.Row | None:
        return self.one("SELECT * FROM habit_streaks WHERE habit_id = ?", (habit_id,))

    def all_streaks(self) -> list[sqlite3.Row]:
        return self.q(
            "SELECT s.*, h.name FROM habit_streaks s JOIN habits h ON h.id = s.habit_id "
            "WHERE h.status = 'active' ORDER BY s.current_streak DESC")

    # ----------------------------------------------------------------- tasks
    def tasks(self, include_completed: bool = True) -> list[sqlite3.Row]:
        sql = ("SELECT t.*, c.name AS category_name, c.color AS category_color, "
               "(SELECT COUNT(*) FROM subtasks s WHERE s.task_id = t.id) AS subtask_total, "
               "(SELECT COUNT(*) FROM subtasks s WHERE s.task_id = t.id AND s.done = 1) "
               "AS subtask_done "
               "FROM tasks t LEFT JOIN categories c ON c.id = t.category_id ")
        if not include_completed:
            sql += "WHERE t.completed = 0 "
        sql += ("ORDER BY t.completed, CASE t.priority WHEN 'High' THEN 0 "
                "WHEN 'Medium' THEN 1 ELSE 2 END, "
                "CASE WHEN t.due_date IS NULL OR t.due_date = '' THEN 1 ELSE 0 END, "
                "t.due_date, t.sort_order, t.id")
        return self.q(sql)

    def task(self, task_id: int) -> sqlite3.Row | None:
        return self.one("SELECT * FROM tasks WHERE id = ?", (task_id,))

    def add_task(self, data: dict, subtasks: list[str] | None = None) -> int:
        payload = {
            "title": data.get("title", "New task"),
            "description": data.get("description", ""),
            "category_id": data.get("category_id"),
            "priority": data.get("priority", "Medium"),
            "due_date": data.get("due_date") or "",
            "due_time": data.get("due_time", ""),
            "recurring": data.get("recurring", "none"),
            "goal_id": data.get("goal_id"),
            "created_at": datetime.now().isoformat(timespec="seconds"),
        }
        cols = ", ".join(payload)
        marks = ", ".join("?" for _ in payload)
        tid = self.execute(f"INSERT INTO tasks({cols}) VALUES ({marks})", payload.values())
        for i, title in enumerate(subtasks or []):
            if title.strip():
                self.execute(
                    "INSERT INTO subtasks(task_id, title, sort_order) VALUES (?, ?, ?)",
                    (tid, title.strip(), i))
        self.refresh_daily_stats()
        return tid

    def update_task(self, task_id: int, data: dict) -> None:
        allowed = {"title", "description", "category_id", "priority", "due_date",
                   "due_time", "recurring", "goal_id", "completed", "completed_at",
                   "sort_order"}
        fields = {k: v for k, v in data.items() if k in allowed}
        if not fields:
            return
        assignments = ", ".join(f"{k} = ?" for k in fields)
        self.execute(f"UPDATE tasks SET {assignments} WHERE id = ?",
                     list(fields.values()) + [task_id])

    def delete_task(self, task_id: int) -> None:
        self.execute("DELETE FROM subtasks WHERE task_id = ?", (task_id,))
        self.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        self.refresh_daily_stats()

    def set_task_completed(self, task_id: int, done: bool) -> None:
        """Completing a recurring task rolls its deadline forward."""
        task = self.task(task_id)
        completed_at = datetime.now().isoformat(timespec="seconds") if done else None
        self.execute("UPDATE tasks SET completed = ?, completed_at = ? WHERE id = ?",
                     (1 if done else 0, completed_at, task_id))
        if done and task is not None:
            self.roll_recurring(task)
        self.refresh_daily_stats()

    def roll_recurring(self, task: sqlite3.Row) -> None:
        rule = task["recurring"] or "none"
        if rule == "none":
            return
        due = _to_date(task["due_date"]) or today()
        if rule == "daily":
            nxt = due + timedelta(days=1)
        elif rule == "weekly":
            nxt = due + timedelta(days=7)
        elif rule == "monthly":
            nxt = due + timedelta(days=30)
        elif rule == "weekdays":
            nxt = due + timedelta(days=1)
            while nxt.weekday() >= 5:
                nxt += timedelta(days=1)
        else:
            return
        self.execute(
            "INSERT INTO tasks(title, description, category_id, priority, due_date, "
            "due_time, recurring, goal_id, created_at) "
            "SELECT title, description, category_id, priority, ?, due_time, recurring, "
            "goal_id, ? FROM tasks WHERE id = ?",
            (nxt.isoformat(), datetime.now().isoformat(timespec="seconds"),
             task["id"]))
        new_id = self.conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        for sub in self.subtasks(task["id"]):
            self.execute("INSERT INTO subtasks(task_id, title, sort_order) VALUES (?, ?, ?)",
                         (new_id, sub["title"], sub["sort_order"]))

    def subtasks(self, task_id: int) -> list[sqlite3.Row]:
        return self.q("SELECT * FROM subtasks WHERE task_id = ? ORDER BY sort_order, id",
                      (task_id,))

    def add_subtask(self, task_id: int, title: str) -> int:
        order = self.scalar("SELECT COALESCE(MAX(sort_order), 0) + 1 FROM subtasks "
                            "WHERE task_id = ?", (task_id,), 1)
        return self.execute(
            "INSERT INTO subtasks(task_id, title, sort_order) VALUES (?, ?, ?)",
            (task_id, title, order))

    def set_subtask_done(self, subtask_id: int, done: bool) -> None:
        self.execute("UPDATE subtasks SET done = ? WHERE id = ?",
                     (1 if done else 0, subtask_id))

    def delete_subtask(self, subtask_id: int) -> None:
        self.execute("DELETE FROM subtasks WHERE id = ?", (subtask_id,))

    # ---------------------------------------------------------------- goals
    def goals(self, status: str | None = None) -> list[sqlite3.Row]:
        if status:
            return self.q("SELECT * FROM goals WHERE status = ? "
                          "ORDER BY target_date IS NULL, target_date", (status,))
        return self.q("SELECT * FROM goals ORDER BY status = 'completed', "
                      "target_date IS NULL, target_date")

    def goal(self, goal_id: int) -> sqlite3.Row | None:
        return self.one("SELECT * FROM goals WHERE id = ?", (goal_id,))

    def add_goal(self, data: dict, habit_ids: list[int] | None = None) -> int:
        gid = self.execute(
            "INSERT INTO goals(title, description, category, target_value, "
            "current_value, unit, target_date, color, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (data.get("title", "New goal"), data.get("description", ""),
             data.get("category", ""), data.get("target_value", 100),
             data.get("current_value", 0), data.get("unit", "%"),
             data.get("target_date") or "", data.get("color", "#8b5cf6"),
             datetime.now().isoformat(timespec="seconds")))
        for hid in habit_ids or []:
            self.link_goal_habit(gid, hid)
        return gid

    def update_goal(self, goal_id: int, data: dict) -> None:
        allowed = {"title", "description", "category", "target_value",
                   "current_value", "unit", "target_date", "status", "color"}
        fields = {k: v for k, v in data.items() if k in allowed}
        if not fields:
            return
        assignments = ", ".join(f"{k} = ?" for k in fields)
        self.execute(f"UPDATE goals SET {assignments} WHERE id = ?",
                     list(fields.values()) + [goal_id])

    def delete_goal(self, goal_id: int) -> None:
        self.execute("DELETE FROM goal_habits WHERE goal_id = ?", (goal_id,))
        self.execute("UPDATE habits SET goal_id = NULL WHERE goal_id = ?", (goal_id,))
        self.execute("UPDATE tasks SET goal_id = NULL WHERE goal_id = ?", (goal_id,))
        self.execute("DELETE FROM goals WHERE id = ?", (goal_id,))

    def link_goal_habit(self, goal_id: int, habit_id: int) -> None:
        self.execute("INSERT OR IGNORE INTO goal_habits(goal_id, habit_id) VALUES (?, ?)",
                     (goal_id, habit_id))
        self.execute("UPDATE habits SET goal_id = ? WHERE id = ?", (goal_id, habit_id))

    def unlink_goal_habit(self, goal_id: int, habit_id: int) -> None:
        self.execute("DELETE FROM goal_habits WHERE goal_id = ? AND habit_id = ?",
                     (goal_id, habit_id))
        self.execute("UPDATE habits SET goal_id = NULL WHERE id = ? AND goal_id = ?",
                     (habit_id, goal_id))

    def goal_habits(self, goal_id: int) -> list[sqlite3.Row]:
        return self.q(
            "SELECT h.* FROM habits h JOIN goal_habits gh ON gh.habit_id = h.id "
            "WHERE gh.goal_id = ? ORDER BY h.name", (goal_id,))

    def goal_progress(self, goal_id: int) -> tuple[float, float, float]:
        """Returns (done_units, target_units, percent 0..1)."""
        goal = self.goal(goal_id)
        if goal is None:
            return (0.0, 1.0, 0.0)
        linked = self.goal_habits(goal_id)
        manual = float(goal["current_value"] or 0)
        target = float(goal["target_value"] or 1) or 1.0
        if not linked:
            done = min(manual, target)
            return (done, target, min(1.0, done / target))
        if goal["unit"] == "sessions":
            done = 0.0
            for h in linked:
                streak = self.streak_row(h["id"])
                done += float(streak["total_success"] if streak else 0)
            return (min(done, target), target, min(1.0, done / target))
        ratios = [self.habit_completion_ratio(h["id"]) for h in linked]
        ratio = sum(ratios) / len(ratios) if ratios else 0.0
        return (ratio * target, target, min(1.0, ratio))

    def habit_completion_ratio(self, habit_id: int) -> float:
        habit = self.habit(habit_id)
        if habit is None:
            return 0.0
        from .services.streak import is_scheduled
        start = self.habit_start(habit)
        earliest = self.one("SELECT MIN(log_date) AS d FROM habit_logs WHERE habit_id = ?",
                            (habit_id,))
        if earliest and earliest["d"]:
            start = min(start, _to_date(earliest["d"]) or start)
        days = [d for d in _days(start, today()) if is_scheduled(dict(habit), d)]
        if not days:
            return 0.0
        marks = ",".join("?" * len(days))
        done = self.scalar(
            f"SELECT COUNT(*) FROM habit_logs WHERE habit_id = ? AND status = 'done' "
            f"AND log_date IN ({marks})", [habit_id] + [d.isoformat() for d in days])
        return min(1.0, done / len(days))

    # -------------------------------------------------------------- routines
    def routines(self) -> list[sqlite3.Row]:
        return self.q("SELECT * FROM routines ORDER BY sort_order, id")

    def routine(self, routine_id: int) -> sqlite3.Row | None:
        return self.one("SELECT * FROM routines WHERE id = ?", (routine_id,))

    def routine_items(self, routine_id: int) -> list[sqlite3.Row]:
        return self.q("SELECT * FROM routine_items WHERE routine_id = ? "
                      "ORDER BY sort_order, id", (routine_id,))

    def add_routine(self, name: str, period: str, time_str: str = "") -> int:
        order = self.scalar("SELECT COALESCE(MAX(sort_order), 0) + 1 FROM routines", (), 1)
        return self.execute(
            "INSERT INTO routines(name, period, reminder_time, sort_order) "
            "VALUES (?, ?, ?, ?)", (name, period, time_str, order))

    def add_routine_item(self, routine_id: int, title: str, time_str: str = "") -> int:
        order = self.scalar("SELECT COALESCE(MAX(sort_order), 0) + 1 "
                            "FROM routine_items WHERE routine_id = ?", (routine_id,), 1)
        return self.execute(
            "INSERT INTO routine_items(routine_id, title, reminder_time, sort_order) "
            "VALUES (?, ?, ?, ?)", (routine_id, title, time_str, order))

    def update_routine_item(self, item_id: int, title: str, time_str: str) -> None:
        self.execute("UPDATE routine_items SET title = ?, reminder_time = ? WHERE id = ?",
                     (title, time_str, item_id))

    def delete_routine_item(self, item_id: int) -> None:
        self.execute("DELETE FROM routine_logs WHERE item_id = ?", (item_id,))
        self.execute("DELETE FROM routine_items WHERE id = ?", (item_id,))

    def update_routine(self, routine_id: int, name: str, time_str: str) -> None:
        self.execute("UPDATE routines SET name = ?, reminder_time = ? WHERE id = ?",
                     (name, time_str, routine_id))

    def routine_done(self, item_id: int, day: str | None = None) -> bool:
        row = self.one("SELECT done FROM routine_logs WHERE item_id = ? AND log_date = ?",
                       (item_id, day or today().isoformat()))
        return bool(row and row["done"])

    def set_routine_done(self, item_id: int, done: bool, day: str | None = None) -> None:
        d = day or today().isoformat()
        self.execute(
            "INSERT INTO routine_logs(item_id, log_date, done) VALUES (?, ?, ?) "
            "ON CONFLICT(item_id, log_date) DO UPDATE SET done = excluded.done",
            (item_id, d, 1 if done else 0))
        self.refresh_daily_stats(d)

    def routine_progress(self, routine_id: int, day: str | None = None) -> tuple[int, int]:
        d = day or today().isoformat()
        total = self.scalar("SELECT COUNT(*) FROM routine_items WHERE routine_id = ?",
                            (routine_id,))
        done = self.scalar(
            "SELECT COUNT(*) FROM routine_logs rl JOIN routine_items ri ON ri.id = rl.item_id "
            "WHERE ri.routine_id = ? AND rl.log_date = ? AND rl.done = 1", (routine_id, d))
        return int(done), int(total)

    # ------------------------------------------------------------- reminders
    def reminders(self, only_enabled: bool = False) -> list[sqlite3.Row]:
        sql = "SELECT * FROM reminders"
        if only_enabled:
            sql += " WHERE enabled = 1"
        return self.q(sql + " ORDER BY time")

    def add_reminder(self, data: dict) -> int:
        return self.execute(
            "INSERT INTO reminders(title, message, time, repeat, weekday, enabled) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (data.get("title", "Reminder"), data.get("message", ""),
             data.get("time", "09:00"), data.get("repeat", "daily"),
             data.get("weekday", 0), 1 if data.get("enabled", True) else 0))

    def update_reminder(self, reminder_id: int, data: dict) -> None:
        allowed = {"title", "message", "time", "repeat", "weekday", "enabled"}
        fields = {k: v for k, v in data.items() if k in allowed}
        if not fields:
            return
        assignments = ", ".join(f"{k} = ?" for k in fields)
        self.execute(f"UPDATE reminders SET {assignments} WHERE id = ?",
                     list(fields.values()) + [reminder_id])

    def delete_reminder(self, reminder_id: int) -> None:
        self.execute("DELETE FROM reminders WHERE id = ?", (reminder_id,))

    def mark_fired(self, key: str) -> None:
        self.execute("INSERT OR REPLACE INTO reminder_fires(key, fired_at) VALUES (?, ?)",
                     (key, datetime.now().isoformat(timespec="seconds")))

    def already_fired(self, key: str) -> bool:
        return self.one("SELECT 1 FROM reminder_fires WHERE key = ?", (key,)) is not None

    # ----------------------------------------------------------------- notes
    def note(self, day: str) -> sqlite3.Row | None:
        return self.one("SELECT * FROM notes WHERE note_date = ?", (day,))

    def save_note(self, day: str, journal: str, achievements: str,
                  plans: str, mood: str = "") -> None:
        self.execute(
            "INSERT INTO notes(note_date, journal, achievements, plans, mood, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(note_date) DO UPDATE SET journal = excluded.journal, "
            "achievements = excluded.achievements, plans = excluded.plans, "
            "mood = excluded.mood, updated_at = excluded.updated_at",
            (day, journal, achievements, plans, mood,
             datetime.now().isoformat(timespec="seconds")))

    def note_dates(self) -> list[str]:
        return [r["note_date"] for r in
                self.q("SELECT note_date FROM notes ORDER BY note_date DESC")]

    def delete_note(self, day: str) -> None:
        self.execute("DELETE FROM notes WHERE note_date = ?", (day,))

    # ----------------------------------------------------------- daily stats
    def refresh_daily_stats(self, day: str | None = None) -> None:
        from .services.streak import is_scheduled
        d = day or today().isoformat()
        target = _to_date(d) or today()
        habits = self.q("SELECT * FROM habits WHERE status != 'archived'")
        total = done = 0
        logs = self.logs_for_date(d)
        for h in habits:
            if is_scheduled(dict(h), target):
                total += 1
                row = logs.get(h["id"])
                if row and row["status"] == "done":
                    done += 1
        tasks = self.q("SELECT completed, due_date FROM tasks")
        tasks_total = sum(1 for t in tasks
                          if t["due_date"] == d or (not t["due_date"] and not t["completed"]))
        tasks_done = sum(1 for t in tasks if t["completed"] and t["due_date"] == d)
        routines_total = self.scalar("SELECT COUNT(*) FROM routine_items")
        routines_done = self.scalar(
            "SELECT COUNT(*) FROM routine_logs WHERE log_date = ? AND done = 1", (d,))
        units = total + tasks_total + routines_total
        achieved = done + tasks_done + routines_done
        productivity = (achieved / units * 100.0) if units else 0.0
        points = done * 10 + tasks_done * 5 + routines_done * 2
        if total and done >= total:
            points += 20
        self.execute(
            "INSERT INTO daily_stats(stat_date, habits_done, habits_total, tasks_done, "
            "tasks_total, routines_done, routines_total, points, productivity) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(stat_date) DO UPDATE SET habits_done = excluded.habits_done, "
            "habits_total = excluded.habits_total, tasks_done = excluded.tasks_done, "
            "tasks_total = excluded.tasks_total, routines_done = excluded.routines_done, "
            "routines_total = excluded.routines_total, points = excluded.points, "
            "productivity = excluded.productivity",
            (d, done, total, tasks_done, tasks_total, routines_done,
             routines_total, points, round(productivity, 1)))

    def stats_for(self, day: str) -> sqlite3.Row | None:
        return self.one("SELECT * FROM daily_stats WHERE stat_date = ?", (day,))

    def stats_range(self, start: date, end: date) -> list[sqlite3.Row]:
        return self.q("SELECT * FROM daily_stats WHERE stat_date >= ? AND stat_date <= ? "
                      "ORDER BY stat_date", (start.isoformat(), end.isoformat()))

    def total_points(self) -> int:
        return int(self.scalar("SELECT COALESCE(SUM(points), 0) FROM daily_stats"))

    # ---------------------------------------------------------- achievements
    def earn_achievement(self, key: str, title: str, description: str,
                         icon: str = "badge") -> bool:
        if self.one("SELECT 1 FROM achievements WHERE key = ?", (key,)):
            return False
        self.execute(
            "INSERT INTO achievements(key, title, description, icon, earned_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (key, title, description, icon,
             datetime.now().isoformat(timespec="seconds")))
        return True

    def achievements(self) -> list[sqlite3.Row]:
        return self.q("SELECT * FROM achievements ORDER BY earned_at DESC")

    def has_achievement(self, key: str) -> bool:
        return self.one("SELECT 1 FROM achievements WHERE key = ?", (key,)) is not None

    # -------------------------------------------------------------- helpers
    def habit_start(self, habit: sqlite3.Row | dict) -> date:
        created = _to_date(habit["created_at"])
        anchor = _to_date(habit["anchor_date"])
        candidates = [d for d in (created, anchor) if d]
        return min(candidates) if candidates else today()

    def recalc_streak(self, habit_id: int) -> None:
        from .services.streak import compute_streak
        habit = self.habit(habit_id)
        if habit is None:
            return
        current, longest, total, best = compute_streak(self, habit)
        self.save_streak(habit_id, current, longest, total, best)

    def habit_scheduled_today(self, day: date | None = None) -> list[sqlite3.Row]:
        from .services.streak import is_scheduled
        d = day or today()
        return [h for h in self.habits()
                if h["status"] == "active" and is_scheduled(dict(h), d)]


def _to_date(value) -> date | None:
    if not value:
        return None
    if isinstance(value, date):
        return value
    try:
        return datetime.fromisoformat(str(value)).date()
    except (ValueError, TypeError):
        return None


def _days(start: date, end: date):
    cur = start
    while cur <= end:
        yield cur
        cur += timedelta(days=1)


_db: Database | None = None


def get_db() -> Database:
    global _db
    if _db is None:
        _db = Database()
    return _db
