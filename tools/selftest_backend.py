"""Headless self-test of the database and the core business rules."""
from __future__ import annotations

import sys
import tempfile
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import today
from app.db import Database
from app.services import backup, export, gamification, seed
from app.services.streak import compute_streak, consistency, is_scheduled

PASS, FAIL = [], []


def check(label: str, condition: bool, detail: str = "") -> None:
    (PASS if condition else FAIL).append(label)
    print(("  PASS  " if condition else "  FAIL  ") + label +
          (f"  [{detail}]" if detail and not condition else ""))


def main() -> int:
    tmp = Path(tempfile.mkdtemp())
    db_path = tmp / "test.db"
    db = Database(db_path)
    seed.seed_starter_data(db)

    check("starter habits seeded", len(db.habits()) == 10,
          str(len(db.habits())))
    check("four routines seeded", len(db.routines()) == 4)
    check("categories seeded", len(db.categories()) >= 6)

    habit = db.habits()[0]
    d0 = today()
    db.set_habit_log(habit["id"], d0.isoformat(), "done")
    db.set_habit_log(habit["id"], d0.isoformat(), "done")
    count = db.scalar("SELECT COUNT(*) FROM habit_logs WHERE habit_id = ?",
                      (habit["id"],))
    check("no duplicate daily completion rows", count == 1, str(count))

    for offset in (1, 2, 3):
        db.set_habit_log(habit["id"],
                         (d0 - timedelta(days=offset)).isoformat(), "done")
    current, longest, total, _best = compute_streak(db, db.habit(habit["id"]))
    check("daily streak counts today", current == 4, f"current={current}")
    check("longest streak recorded", longest >= 4, f"longest={longest}")
    check("total successes tracked", total == 4, f"total={total}")

    # a missed day breaks the streak
    db.set_habit_log(habit["id"],
                     (d0 - timedelta(days=4)).isoformat(), "missed")
    current, _l, _t, _b = compute_streak(db, db.habit(habit["id"]))
    check("missed day does not extend streak", current == 4, f"current={current}")

    # rest days (weekly schedule) do not break the streak
    wid = db.add_habit({"name": "Gym", "schedule_type": "weekly",
                        "schedule_days": "1,3,5"})
    base = d0 - timedelta(days=7)  # last week's Monday
    for offset in (0, 2, 4):
        day = base + timedelta(days=offset)
        db.set_habit_log(wid, day.isoformat(), "done")
    today_extra = 1 if d0.isoweekday() == 1 else 0
    if today_extra:
        db.set_habit_log(wid, d0.isoformat(), "done")
    wcurrent, wlongest, wtotal, _wb = compute_streak(db, db.habit(wid))
    check("weekly habit only logs scheduled days", wtotal == 3 + today_extra,
          f"total={wtotal}")
    check("rest days preserve streak", wlongest == 3 + today_extra,
          f"longest={wlongest}")
    check("weekly schedule respected",
          is_scheduled(dict(db.habit(wid)), base) and
          not is_scheduled(dict(db.habit(wid)), base + timedelta(days=1)))

    # custom interval schedule
    cid = db.add_habit({"name": "Deep clean", "schedule_type": "custom",
                        "interval_days": 3, "anchor_date": d0.isoformat()})
    check("custom interval scheduled today",
          is_scheduled(dict(db.habit(cid)), d0))
    check("custom interval skips middle days",
          not is_scheduled(dict(db.habit(cid)), d0 + timedelta(days=1)))
    check("custom interval hits every 3rd day",
          is_scheduled(dict(db.habit(cid)), d0 + timedelta(days=3)))

    ratio = consistency(db, db.habit(habit["id"]), days=7)
    check("consistency percentage computed", 0 <= ratio <= 100, str(ratio))

    # tasks
    tid = db.add_task({"title": "Write report", "priority": "High",
                       "due_date": d0.isoformat(), "recurring": "daily"},
                      ["Outline", "Draft", "Review"])
    check("subtasks saved", len(db.subtasks(tid)) == 3)
    db.set_task_completed(tid, True)
    check("task marked complete", bool(db.task(tid)["completed"]))
    pending = [t for t in db.tasks() if not t["completed"]]
    check("recurring task rolled forward",
          any(t["title"] == "Write report" for t in pending), str(len(pending)))
    rolled = [t for t in pending if t["title"] == "Write report"][0]
    check("rolled task has a future deadline",
          rolled["due_date"] == (d0 + timedelta(days=1)).isoformat())
    check("rolled task keeps subtasks", len(db.subtasks(rolled["id"])) == 3)

    # goals linked to habits
    gid = db.add_goal({"title": "Read 12 books", "target_value": 12,
                       "unit": "sessions", "target_date": "2026-12-31"},
                      [habit["id"]])
    done_units, target_units, pct = db.goal_progress(gid)
    check("goal progress from linked habits", done_units >= 4 and target_units == 12,
          f"{done_units}/{target_units} {pct:.2f}")

    # routines
    routine = db.routines()[0]
    items = db.routine_items(routine["id"])
    db.set_routine_done(items[0]["id"], True)
    done_r, total_r = db.routine_progress(routine["id"])
    check("routine completion recorded", done_r == 1 and total_r >= 1,
          f"{done_r}/{total_r}")

    # notes
    db.save_note(d0.isoformat(), "Ran 5k", "Finished report", "Plan tomorrow", "good")
    db.save_note(d0.isoformat(), "Ran 6k", "Finished report", "Plan tomorrow", "great")
    check("note upserts per date", db.note(d0.isoformat())["journal"] == "Ran 6k")
    check("note list has one entry", len(db.note_dates()) == 1)

    # reminders
    rid = db.add_reminder({"title": "Stretch", "time": "15:00"})
    db.mark_fired(f"reminder:{rid}:{d0}")
    check("reminder fire recorded once",
          db.already_fired(f"reminder:{rid}:{d0}") and
          db.already_fired(f"reminder:{rid}:{d0}"))
    db.execute("DELETE FROM reminder_fires")
    check("reminder fires reset", not db.already_fired(f"reminder:{rid}:{d0}"))

    # stats & gamification
    db.refresh_daily_stats(d0.isoformat())
    stats = db.stats_for(d0.isoformat())
    check("daily stats computed", stats is not None and stats["habits_total"] > 0)
    check("productivity bounded", 0 <= (stats["productivity"] if stats else 0) <= 100)
    awards = gamification.check_awards(db)
    check("achievement unlocked", len(awards) >= 1, str(awards))
    check("achievement not awarded twice",
          len(gamification.check_awards(db)) == 0)
    level, title, _into, _need = gamification.level_for(db.total_points())
    check("level computed", level >= 1 and bool(title), f"{level} {title}")

    # backup + restore round trip
    bk = backup.create_backup(db, "test")
    check("backup file created", bk.exists() and bk.stat().st_size > 0)
    before = db.scalar("SELECT COUNT(*) FROM habits")
    db.close()
    backup.restore_backup(bk)
    db = Database(db_path)
    check("data survives restore",
          db.scalar("SELECT COUNT(*) FROM habits") == before)

    # exports
    folder = export.export_all(db, tmp)
    check("csv export written", (folder / "habits.csv").exists()
          and (folder / "daily_stats.csv").exists())
    report = export.export_report(db, tmp)
    check("report csv written", report.exists())

    # persistence across a fresh connection
    db.close()
    db = Database(db_path)
    check("data persists after restart", len(db.habits()) >= 12,
          str(len(db.habits())))
    db.close()

    print(f"\n{len(PASS)} passed, {len(FAIL)} failed")
    if FAIL:
        print("FAILURES: " + ", ".join(FAIL))
    return 0 if not FAIL else 1


if __name__ == "__main__":
    raise SystemExit(main())
