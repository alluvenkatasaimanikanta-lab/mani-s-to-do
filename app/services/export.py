"""CSV export for reports and a complete data dump."""
from __future__ import annotations

import csv
from datetime import date, datetime, timedelta
from pathlib import Path

from ..config import EXPORT_DIR, today


def _write(path: Path, header: list[str], rows: list[list]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.writer(fh)
        writer.writerow(header)
        writer.writerows(rows)
    return path


def export_report(db, folder: str | Path | None = None,
                  start: date | None = None, end: date | None = None) -> Path:
    """Productivity report over a date range as a single CSV."""
    end = end or today()
    start = start or (end - timedelta(days=29))
    folder = Path(folder or EXPORT_DIR)
    rows = []
    for stat in db.stats_range(start, end):
        rows.append([
            stat["stat_date"], stat["habits_done"], stat["habits_total"],
            stat["tasks_done"], stat["tasks_total"], stat["routines_done"],
            stat["routines_total"], stat["points"], stat["productivity"],
        ])
    name = f"momentum_report_{start.isoformat()}_{end.isoformat()}.csv"
    return _write(folder / name,
                  ["Date", "Habits Done", "Habits Scheduled", "Tasks Done",
                   "Tasks Due", "Routine Items Done", "Routine Items",
                   "Points", "Productivity %"],
                  rows)


def export_habit_stats(db, folder: str | Path | None = None) -> Path:
    folder = Path(folder or EXPORT_DIR)
    rows = []
    for h in db.habits(include_archived=True):
        streak = db.streak_row(h["id"])
        consistent = db.habit_completion_ratio(h["id"]) * 100
        rows.append([
            h["name"], h["category_name"] or "Uncategorised", h["schedule_type"],
            h["status"], h["target_value"], h["target_unit"],
            (streak["current_streak"] if streak else 0),
            (streak["longest_streak"] if streak else 0),
            (streak["total_success"] if streak else 0),
            round(consistent, 1),
        ])
    return _write(folder / "momentum_habit_stats.csv",
                  ["Habit", "Category", "Schedule", "Status", "Target", "Unit",
                   "Current Streak", "Longest Streak", "Total Completions",
                   "Consistency %"], rows)


def export_all(db, folder: str | Path | None = None) -> Path:
    """Write every table to its own CSV inside a timestamped folder."""
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = Path(folder or EXPORT_DIR) / f"momentum_export_{stamp}"
    out.mkdir(parents=True, exist_ok=True)

    _write(out / "habits.csv",
           ["id", "name", "description", "category", "schedule_type", "schedule_days",
            "interval_days", "target_value", "target_unit", "reminder_time", "status",
            "created_at"],
           [[h["id"], h["name"], h["description"], h["category_name"] or "",
             h["schedule_type"], h["schedule_days"], h["interval_days"],
             h["target_value"], h["target_unit"], h["reminder_time"], h["status"],
             h["created_at"]] for h in db.habits(include_archived=True)])

    _write(out / "habit_logs.csv",
           ["habit_id", "habit", "date", "status", "value", "note", "created_at"],
           [[r["habit_id"], r["habit_name"], r["log_date"], r["status"],
             r["value"], r["note"], r["created_at"]]
            for r in db.q("SELECT l.*, h.name AS habit_name FROM habit_logs l "
                          "JOIN habits h ON h.id = l.habit_id ORDER BY l.log_date")])

    _write(out / "tasks.csv",
           ["id", "title", "description", "category", "priority", "due_date",
            "due_time", "recurring", "completed", "completed_at", "created_at"],
           [[t["id"], t["title"], t["description"], t["category_name"] or "",
             t["priority"], t["due_date"], t["due_time"], t["recurring"],
             t["completed"], t["completed_at"] or "", t["created_at"]]
            for t in db.tasks()])

    _write(out / "subtasks.csv", ["task_id", "title", "done"],
           [[s["task_id"], s["title"], s["done"]]
            for s in db.q("SELECT * FROM subtasks ORDER BY task_id, sort_order")])

    _write(out / "goals.csv",
           ["id", "title", "description", "category", "target_value", "unit",
            "target_date", "status"],
           [[g["id"], g["title"], g["description"], g["category"],
             g["target_value"], g["unit"], g["target_date"], g["status"]]
            for g in db.goals()])

    _write(out / "routines.csv", ["routine", "period", "item", "reminder_time"],
           [[r["routine_name"], r["period"], r["title"], r["reminder_time"]]
            for r in db.q("SELECT ri.*, r.name AS routine_name, r.period "
                          "FROM routine_items ri JOIN routines r ON r.id = ri.routine_id "
                          "ORDER BY r.sort_order, ri.sort_order")])

    _write(out / "notes.csv", ["date", "journal", "achievements", "plans", "mood"],
           [[n["note_date"], n["journal"], n["achievements"], n["plans"], n["mood"]]
            for n in db.q("SELECT * FROM notes ORDER BY note_date")])

    _write(out / "daily_stats.csv",
           ["date", "habits_done", "habits_total", "tasks_done", "tasks_total",
            "routines_done", "routines_total", "points", "productivity"],
           [[s["stat_date"], s["habits_done"], s["habits_total"], s["tasks_done"],
             s["tasks_total"], s["routines_done"], s["routines_total"], s["points"],
             s["productivity"]]
            for s in db.q("SELECT * FROM daily_stats ORDER BY stat_date")])

    _write(out / "achievements.csv", ["key", "title", "description", "earned_at"],
           [[a["key"], a["title"], a["description"], a["earned_at"]]
            for a in db.achievements()])

    export_habit_stats(db, out)
    return out
