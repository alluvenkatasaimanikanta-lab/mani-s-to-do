"""Points, levels and achievement badges."""
from __future__ import annotations

from datetime import date, timedelta

from ..config import today

POINTS_HABIT = 10
POINTS_TASK = 5
POINTS_ROUTINE = 2
POINTS_PERFECT_DAY = 20

LEVELS = [
    (0, "Starter"), (250, "Builder"), (600, "Focused"), (1200, "Consistent"),
    (2000, "Disciplined"), (3200, "Relentless"), (5000, "Master"),
    (8000, "Legend"),
]

BADGES = [
    ("first_habit", "First Step", "Complete your first habit", "spark"),
    ("habits_10", "Getting Started", "Complete 10 habits", "flame"),
    ("habits_50", "Momentum", "Complete 50 habits", "bolt"),
    ("habits_200", "Unstoppable", "Complete 200 habits", "crown"),
    ("streak_7", "One Week Strong", "Reach a 7 day streak", "flame"),
    ("streak_30", "Thirty Day Champion", "Reach a 30 day streak", "crown"),
    ("streak_100", "Century Club", "Reach a 100 day streak", "crown"),
    ("perfect_day", "Perfect Day", "Complete every habit in one day", "star"),
    ("perfect_week", "Perfect Week", "7 perfect days in a row", "star"),
    ("tasks_10", "Task Crusher", "Complete 10 tasks", "check"),
    ("tasks_50", "Task Machine", "Complete 50 tasks", "check"),
    ("goal_done", "Goal Getter", "Complete a goal", "target"),
    ("routine_master", "Routine Master", "Finish a full routine in one day", "clock"),
    ("early_bird", "Early Bird", "Complete a habit before 7 AM", "sun"),
]

BADGE_BY_KEY = {b[0]: b for b in BADGES}


def level_for(points: int) -> tuple[int, str, int, int]:
    """Returns (level_number, title, points_into_level, points_needed)."""
    idx = 0
    for i, (threshold, _title) in enumerate(LEVELS):
        if points >= threshold:
            idx = i
    start = LEVELS[idx][0]
    end = LEVELS[idx + 1][0] if idx + 1 < len(LEVELS) else start + 3000
    return (idx + 1, LEVELS[idx][1], points - start, end - start)


def level_progress(points: int) -> float:
    _n, _t, into, need = level_for(points)
    return min(1.0, into / need) if need else 1.0


def total_habit_completions(db) -> int:
    return int(db.scalar("SELECT COUNT(*) FROM habit_logs WHERE status = 'done'"))


def total_tasks_completed(db) -> int:
    return int(db.scalar("SELECT COUNT(*) FROM tasks WHERE completed = 1"))


def check_awards(db) -> list[dict]:
    """Awards any newly earned badges; returns the new ones for celebration."""
    new: list[dict] = []
    habits_done = total_habit_completions(db)
    tasks_done = total_tasks_completed(db)
    best_streak = int(db.scalar("SELECT COALESCE(MAX(current_streak), 0) "
                                "FROM habit_streaks"))
    longest_streak = int(db.scalar("SELECT COALESCE(MAX(longest_streak), 0) "
                                   "FROM habit_streaks"))
    perfect = _perfect_days(db)
    goals_done = int(db.scalar("SELECT COUNT(*) FROM goals WHERE status = 'completed'"))
    routine_full = int(db.scalar(
        "SELECT COUNT(*) FROM (SELECT ri.routine_id FROM routine_items ri "
        "JOIN routine_logs rl ON rl.item_id = ri.id AND rl.done = 1 "
        "AND rl.log_date = ? GROUP BY ri.routine_id HAVING COUNT(*) = "
        "(SELECT COUNT(*) FROM routine_items x WHERE x.routine_id = ri.routine_id))",
        (today().isoformat(),)))
    early = int(db.scalar(
        "SELECT COUNT(*) FROM habit_logs WHERE status = 'done' "
        "AND substr(created_at, 12, 2) < '07'"))

    checks = {
        "first_habit": habits_done >= 1,
        "habits_10": habits_done >= 10,
        "habits_50": habits_done >= 50,
        "habits_200": habits_done >= 200,
        "streak_7": max(best_streak, longest_streak) >= 7,
        "streak_30": max(best_streak, longest_streak) >= 30,
        "streak_100": max(best_streak, longest_streak) >= 100,
        "perfect_day": perfect >= 1,
        "perfect_week": perfect >= 7,
        "tasks_10": tasks_done >= 10,
        "tasks_50": tasks_done >= 50,
        "goal_done": goals_done >= 1,
        "routine_master": routine_full >= 1,
        "early_bird": early >= 1,
    }
    for key, passed in checks.items():
        if not passed:
            continue
        spec = BADGE_BY_KEY.get(key)
        if not spec:
            continue
        if db.earn_achievement(key, spec[1], spec[2], spec[3]):
            new.append({"key": key, "title": spec[1], "description": spec[2],
                        "icon": spec[3]})
    return new


def _perfect_days(db, horizon: int = 60) -> int:
    """Perfect days within the recent window (used for the weekly badge)."""
    count = 0
    cursor = today()
    for _ in range(horizon):
        day = cursor.isoformat()
        stats = db.stats_for(day)
        if stats and stats["habits_total"] and stats["habits_done"] >= stats["habits_total"]:
            count += 1
        cursor -= timedelta(days=1)
    return count


def weekly_points(db, ref: date | None = None) -> int:
    ref = ref or today()
    start = ref - timedelta(days=ref.weekday())
    return int(db.scalar(
        "SELECT COALESCE(SUM(points), 0) FROM daily_stats "
        "WHERE stat_date >= ? AND stat_date <= ?",
        (start.isoformat(), ref.isoformat())))
