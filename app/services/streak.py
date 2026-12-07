"""Streak and scheduling maths.

A habit is "scheduled" on some days (daily), chosen weekdays (weekly) or every
N days from an anchor (custom). Days that are not scheduled are rest days: they
never break a streak.
"""
from __future__ import annotations

from datetime import date, timedelta

from ..config import today


def is_scheduled(habit: dict, d: date) -> bool:
    kind = (habit.get("schedule_type") or "daily").lower()
    if kind == "daily":
        return True
    if kind == "weekly":
        raw = str(habit.get("schedule_days") or "1,2,3,4,5,6,7")
        days = {int(x) for x in raw.split(",") if x.strip().isdigit()}
        return (d.isoweekday()) in days
    if kind == "custom":
        anchor = habit.get("anchor_date") or habit.get("created_at") or ""
        try:
            start = date.fromisoformat(str(anchor)[:10])
        except ValueError:
            start = today()
        interval = max(1, int(habit.get("interval_days") or 2))
        diff = (d - start).days
        return diff >= 0 and diff % interval == 0
    return True


def schedule_label(habit: dict) -> str:
    kind = (habit.get("schedule_type") or "daily").lower()
    if kind == "daily":
        return "Every day"
    if kind == "weekly":
        raw = str(habit.get("schedule_days") or "")
        days = [int(x) for x in raw.split(",") if x.strip().isdigit()]
        names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        chosen = [names[i - 1] for i in sorted(set(days)) if 1 <= i <= 7]
        if len(chosen) == 7:
            return "Every day"
        if chosen == ["Mon", "Tue", "Wed", "Thu", "Fri"]:
            return "Weekdays"
        if chosen == ["Sat", "Sun"]:
            return "Weekends"
        return ", ".join(chosen) if chosen else "No days"
    interval = int(habit.get("interval_days") or 2)
    return f"Every {interval} days"


def scheduled_dates(habit: dict, start: date, end: date):
    cur = start
    while cur <= end:
        if is_scheduled(habit, cur):
            yield cur
        cur += timedelta(days=1)


def compute_streak(db, habit, horizon_days: int = 3650) -> tuple[int, int, int, str | None]:
    """Returns (current, longest, total_success, best_date)."""
    habit_dict = dict(habit)
    logs = db.habit_history(habit["id"])
    start = db.habit_start(habit_dict)
    if logs:  # backfilled history can be older than the creation date
        try:
            earliest = date.fromisoformat(min(logs))
            start = min(start, earliest)
        except ValueError:
            pass
    hard_floor = today() - timedelta(days=horizon_days)
    if start < hard_floor:
        start = hard_floor

    total = sum(1 for v in logs.values() if v == "done")
    if not logs:
        return (0, 0, 0, None)

    # --- longest run ---------------------------------------------------------
    longest = 0
    run = 0
    best_date = None
    run_end = None
    for d in scheduled_dates(habit_dict, start, today()):
        if logs.get(d.isoformat()) == "done":
            run += 1
            run_end = d
            if run > longest:
                longest = run
                best_date = run_end.isoformat()
        else:
            run = 0

    # --- current run (walk backwards over scheduled days) ---------------------
    current = 0
    cursor = today()
    guard = 0
    while cursor >= start and guard < horizon_days + 2:
        guard += 1
        if is_scheduled(habit_dict, cursor):
            status = logs.get(cursor.isoformat())
            if status == "done":
                current += 1
            elif cursor == today() and status is None:
                # today is still open: do not break the streak yet
                pass
            else:
                break
        cursor -= timedelta(days=1)

    return (current, longest, total, best_date)


def perfect_day_streak(db, horizon_days: int = 400) -> int:
    """Consecutive days where every scheduled habit was completed."""
    from .streak import is_scheduled  # local alias for clarity

    streak = 0
    cursor = today()
    guard = 0
    while guard < horizon_days:
        guard += 1
        scheduled = [h for h in db.habits() if is_scheduled(dict(h), cursor)]
        if not scheduled:
            cursor -= timedelta(days=1)
            continue
        logs = db.logs_for_date(cursor.isoformat())
        done = sum(1 for h in scheduled
                   if logs.get(h["id"]) and logs[h["id"]]["status"] == "done")
        if done == len(scheduled):
            streak += 1
        elif cursor == today():
            pass  # today still in progress
        else:
            break
        cursor -= timedelta(days=1)
    return streak


def activity_streak(db, horizon_days: int = 400) -> int:
    """Consecutive days with at least one completed habit (or task/routine)."""
    streak = 0
    cursor = today()
    guard = 0
    while guard < horizon_days:
        guard += 1
        day = cursor.isoformat()
        habits = db.scalar("SELECT COUNT(*) FROM habit_logs WHERE log_date = ? "
                           "AND status = 'done'", (day,))
        tasks = db.scalar("SELECT COUNT(*) FROM tasks WHERE substr(completed_at, 1, 10) = ?",
                          (day,))
        routines = db.scalar("SELECT COUNT(*) FROM routine_logs WHERE log_date = ? "
                             "AND done = 1", (day,))
        productive = (habits + tasks + routines) > 0
        if productive:
            streak += 1
        elif cursor == today():
            pass
        else:
            break
        cursor -= timedelta(days=1)
    return streak


def consistency(db, habit, days: int = 30) -> float:
    """Completion ratio over the last `days` scheduled days (0..100)."""
    habit_dict = dict(habit)
    end = today()
    start = end - timedelta(days=days - 1)
    logs = db.habit_history(habit["id"], start, end)
    scheduled = list(scheduled_dates(habit_dict, start, end))
    if not scheduled:
        return 0.0
    done = sum(1 for d in scheduled if logs.get(d.isoformat()) == "done")
    return round(done / len(scheduled) * 100, 1)


def best_habit_streak(db) -> tuple[dict | None, int]:
    rows = db.all_streaks()
    if not rows:
        return (None, 0)
    top = max(rows, key=lambda r: r["current_streak"])
    return (dict(top), int(top["current_streak"]))


def milestone_for(streak: int) -> str | None:
    for m, label in ((365, "1 Year"), (180, "6 Months"), (100, "100 Days"),
                     (60, "60 Days"), (30, "30 Days"), (21, "21 Days"),
                     (14, "2 Weeks"), (7, "1 Week"), (3, "3 Days")):
        if streak >= m:
            return label
    return None


def next_milestone(streak: int) -> tuple[int, str] | None:
    for m, label in ((3, "3-Day Spark"), (7, "7-Day Streak"), (14, "Two Weeks"),
                     (21, "21-Day Habit"), (30, "30-Day Champion"),
                     (60, "60-Day Legend"), (100, "Century Club"),
                     (180, "Half Year"), (365, "One Year")):
        if streak < m:
            return (m, label)
    return None
