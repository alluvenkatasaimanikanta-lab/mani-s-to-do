"""First-run starter content: categories, habits, routines, reminders."""
from __future__ import annotations

from ..config import ACCENTS, START_HINTS

STARTER_CATEGORIES = [
    ("Health", "#10b981", "habit"),
    ("Learning", "#6c8cff", "habit"),
    ("Mind", "#8b5cf6", "habit"),
    ("Discipline", "#f59e0b", "habit"),
    ("Work", "#06b6d4", "task"),
    ("Personal", "#ec4899", "task"),
]

STARTER_HABITS = [
    ("Wake up at 5:00 AM", "Discipline", "Both feet on the floor by 5. No snooze.",
     "05:00", "sun", "#f59e0b", 1, "time"),
    ("Exercise", "Health", "30 minutes of movement, any kind.",
     "06:00", "exercise", "#10b981", 30, "minutes"),
    ("Drink 3 litres of water", "Health", "Spread it across the day.",
     "10:00", "water", "#06b6d4", 3, "litres"),
    ("Study cybersecurity", "Learning", "One focused study block.",
     "19:00", "shield", "#6c8cff", 1, "session"),
    ("Learn Python", "Learning", "Practice code or read documentation.",
     "20:00", "code", "#8b5cf6", 1, "session"),
    ("Practice ethical hacking", "Learning", "Labs, CTFs or write-ups.",
     "21:00", "target", "#ef4444", 1, "session"),
    ("Read books", "Mind", "At least 20 pages.",
     "21:30", "book", "#eab308", 20, "pages"),
    ("Meditation", "Mind", "10 quiet minutes.",
     "06:30", "meditate", "#14b8a6", 10, "minutes"),
    ("Avoid social media", "Discipline", "No scrolling before the day's work is done.",
     "", "nophone", "#ec4899", 1, "day",),
    ("Sleep on time", "Health", "Lights out by 22:30.",
     "22:15", "moon", "#6366f1", 1, "time"),
]

STARTER_ROUTINES = {
    "Morning": [
        ("Drink a glass of water", "05:10"),
        ("Stretch for 5 minutes", "05:15"),
        ("Review daily habits", "05:30"),
        ("Plan the top 3 tasks", "05:45"),
    ],
    "Afternoon": [
        ("Take a short walk", "13:00"),
        ("Hydrate and reset", "14:30"),
        ("Review goal progress", "16:00"),
    ],
    "Evening": [
        ("Finish outstanding tasks", "18:30"),
        ("Study session", "19:30"),
        ("Tidy the desk", "21:00"),
    ],
    "Night": [
        ("No screens 30 minutes before bed", "22:00"),
        ("Write tomorrow's plan", "22:10"),
        ("Lights out", "22:30"),
    ],
}


def seed_starter_data(db) -> None:
    if db.get_setting("seeded", "0") == "1":
        return
    add_starter_content(db)
    db.set_setting("seeded", "1")


def add_starter_habits(db) -> int:
    """Adds any starter habit that is not present yet; returns how many."""
    cat_ids = {c["name"]: c["id"] for c in db.categories("habit")}
    for name, color, _kind in STARTER_CATEGORIES:
        if name not in cat_ids:
            cat_ids[name] = db.add_category(name, color, _kind)
    existing = {h["name"].strip().lower()
                for h in db.habits(include_archived=True)}
    added = 0
    for name, cat, desc, reminder, icon, color, target, unit in STARTER_HABITS:
        if name.strip().lower() in existing:
            continue
        db.add_habit({
            "name": name, "description": desc,
            "category_id": cat_ids.get(cat),
            "schedule_type": "daily", "reminder_time": reminder,
            "color": color, "icon": icon,
            "target_value": target, "target_unit": unit,
        })
        added += 1
    db.refresh_daily_stats()
    return added


def add_starter_content(db) -> None:
    cat_ids: dict[str, int] = {}
    for name, color, kind in STARTER_CATEGORIES:
        cat_ids[name] = db.add_category(name, color, kind)

    existing = {h["name"].lower() for h in db.habits(include_archived=True)}
    # only seed the habit list when the user has no habits at all
    if not existing:
        for i, (name, cat, desc, reminder, icon, color, target, unit) in enumerate(
                STARTER_HABITS):
            db.add_habit({
                "name": name, "description": desc,
                "category_id": cat_ids.get(cat),
                "schedule_type": "daily", "reminder_time": reminder,
                "color": color, "icon": icon,
                "target_value": target, "target_unit": unit,
                "sort_order": i,
            })

    if not db.routines():
        for i, (period, items) in enumerate(STARTER_ROUTINES.items()):
            rid = db.add_routine(f"{period} routine", period,
                                 START_HINTS.get(period, "07:00"))
            db.execute("UPDATE routines SET sort_order = ? WHERE id = ?", (i, rid))
            for title, when in items:
                db.add_routine_item(rid, title, when)

    db.refresh_daily_stats()
