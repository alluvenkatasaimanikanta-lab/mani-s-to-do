# Momentum — Habit Tracker & Daily Planner

A Windows desktop app for building habits, planning days and seeing progress.
It runs completely offline, stores everything in a local SQLite database, and
never needs Python or an internet connection on the machine where it is
installed.

Built with Python, PySide6 (Qt 6), SQLite and Matplotlib.

---

## What's inside

| Section | What it does |
| --- | --- |
| **Dashboard** | Today's productivity ring, habit/task counters, current streak, level and points, focus lists, routines and a weekly summary |
| **My Habits** | Create, edit, pause, archive and delete habits with daily / weekly / custom schedules, categories, targets, colours, icons, notes and full history |
| **To-Do Tasks** | Deadlines, priorities, categories, descriptions, subtasks, recurring tasks, search and filters |
| **Calendar** | Month, week and day views with habit marks, task deadlines and the day's journal |
| **Daily Routine** | Morning, afternoon, evening and night routines with custom activities and reminder times |
| **Goals** | Target dates, measurable targets, linked habits and progress |
| **Analytics** | Productivity trend, habit consistency, daily volume, donut splits, calendar heatmap, streak table, badges, CSV export |
| **Notes** | Daily journal, achievements and tomorrow's plan, saved per date |
| **Settings** | Theme (dark/light), accent colour, notifications, start with Windows, backup/restore, exports |

Extras: Windows toast notifications for reminders and habit/task reminders,
streak celebrations, 14 badges across 8 levels, automatic daily backups, and
a system-tray icon with a "today at a glance" summary.

---

## Install (on any Windows 10/11 PC)

Two options:

1. **Installer (recommended)** — run `Momentum-Setup-1.0.0.exe` from
   `dist\installer\`. It installs per-user into
   `%LOCALAPPDATA%\Programs\Momentum`, creates a **Start Menu** shortcut and,
   if you leave the task ticked, a **Desktop** shortcut. No administrator
   rights are needed.
2. **Portable** — copy the whole `dist\Momentum` folder anywhere and run
   `Momentum.exe`. Create a shortcut to it on the Desktop if you like.

Both options need the `_internal` folder to stay next to `Momentum.exe`.

Nothing is downloaded at runtime: the app works offline from the first launch.

---

## Where your data lives

```
%APPDATA%\Momentum\
    momentum.db      the database (habits, tasks, goals, notes, everything)
    backups\         automatic + manual backups
    exports\         CSV exports
    app.log          startup and error log
```

- The database is created on first launch and seeded with 10 starter habits
  (wake at 5 AM, exercise, 3 L water, cybersecurity, Python, ethical hacking,
  reading, meditation, no social media, sleep on time), plus routines, sample
  tasks and a starter goal. Edit or delete anything you don't want.
- **Backup:** Settings → *Create backup now* (a timestamped file in `backups\`).
  A backup is also written automatically on the first launch of each day.
- **Restore:** Settings → *Restore backup*, pick a `.db` file. The app closes
  the database, restores it and rebuilds every page.
- **Export:** Settings / Analytics → export all tables or a 30-day productivity
  report as CSV into `exports\`.
- Uninstalling does **not** delete `%APPDATA%\Momentum`, so your history
  survives a reinstall. Delete that folder yourself if you want a clean slate.

---

## Everyday use

- **Complete a habit** with the round check button on its row, or click a day
  in the seven-dot strip to backfill an earlier day.
- **Rest days don't break streaks:** days a habit isn't scheduled (weekly or
  custom schedules) are skipped when computing streaks.
- **Reminders** fire as Windows notifications. They keep working when the
  window is minimized or closed to the tray, as long as the tray icon is
  running (right-click it → *Quit* to stop completely).
- **Closing the window** hides it to the tray by default. Change that in
  Settings if you would rather have it quit.
- **Start with Windows** is a switch in Settings; it writes a per-user Run
  entry, so no admin rights are required.

---

## Build from source

Requirements: Windows 10/11, Python 3.11 or newer (built and tested with
3.15), and Git Bash or PowerShell for the commands.

```bash
# 1. create an isolated environment and install dependencies
py -3 -m venv .venv
./.venv/Scripts/python.exe -m pip install --upgrade pip
./.venv/Scripts/python.exe -m pip install -r requirements.txt

# 2. run from source
./.venv/Scripts/python.exe run.py
```

`requirements.txt` pins `PySide6-Essentials` (the full `PySide6` package pulls
in a large WebEngine download the app does not need), plus Matplotlib,
Pillow (icon generation) and PyInstaller.

### Self-checks

```bash
# backend regression suite: streaks, rest days, recurring tasks, goals,
# routines, notes, reminders, backup/restore, CSV export, persistence
./.venv/Scripts/python.exe tools/selftest_backend.py

# offscreen UI test: builds all 9 pages, charts and dialogs, toggles a habit
# and a task, fires a reminder, switches themes; writes build/ui_dashboard.png
./.venv/Scripts/python.exe tools/smoke_ui.py

# same test rendered with real Windows fonts (useful to eyeball the layout)
QT_QPA_PLATFORM=windows ./.venv/Scripts/python.exe tools/smoke_ui.py
```

### Build the executable

PyInstaller is run in one-folder mode (fast startup, easy to sign/patch):

```bash
ASSETS="$(cygpath -w "$PWD/assets")"
ICON="$(cygpath -w "$PWD/assets/icon.ico")"
./.venv/Scripts/pyinstaller.exe --noconfirm --clean --windowed \
    --name Momentum --icon "$ICON" --add-data "$ASSETS;assets" \
    --distpath dist --workpath build/pyinstaller --specpath build run.py
```

Output: `dist/Momentum/Momentum.exe` plus `dist/Momentum/_internal/`.

`cygpath` is used because paths with spaces or apostrophes (and Git Bash's
`/c/...` form) are otherwise resolved relative to `--specpath`/`--workpath`,
which is what makes the "unable to find assets / icon" errors appear. From
PowerShell, pass plain absolute `C:\...` paths instead.

### Build the installer

`installer/setup.iss` is an [Inno Setup](https://jrsoftware.org/isinfo.php) 6
script. It packages `dist\Momentum`, installs per-user, and creates the Start
Menu and optional Desktop shortcuts.

1. Build the EXE first (above).
2. Install Inno Setup 6 (it is not installed on this machine):
   `winget install --id JRSoftware.InnoSetup -e`
3. Compile, either
   - with the GUI: open `installer\setup.iss` and press **F9**, or
   - from a terminal:
     `"/c/Program Files (x86)/Inno Setup 6/ISCC.exe" installer/setup.iss`

The result is `dist/installer/Momentum-Setup-1.0.0.exe`.

The installer deliberately does not add a Startup entry: "Start with Windows"
is a setting inside the app, so it can be turned off in one place. Uninstall
leaves `%APPDATA%\Momentum` untouched.

---

## Project layout

```
Momentum/
  run.py                     launcher (development + PyInstaller entry point)
  requirements.txt
  app/
    main.py                  QApplication setup, startup sequence, error dialog
    config.py                paths (%APPDATA%), constants, date helpers
    db.py                    SQLite schema and all data access
    services/                streak, gamification, notifications, reminders,
                             backup, export, autostart, seed data
    ui/                      theme, icons, widgets, charts, dialogs, main window
      pages/                 the nine sections
  assets/                    icon.ico / icon.png (generated by tools/make_icon.py)
  installer/setup.iss        Inno Setup script
  tools/                     selftest_backend.py, smoke_ui.py, make_icon.py
  dist/Momentum/             built application (after PyInstaller)
```

---

## Troubleshooting

- **"Windows protected your PC"** on first run of an unsigned build: click
  *More info → Run anyway*. The binary is unsigned because no code-signing
  certificate is attached; signing it removes this prompt.
- **No notifications:** Settings → notifications must be on, and Windows
  notifications for Momentum must not be disabled in
  *Settings → System → Notifications*. Reminders are checked every 20 seconds
  and fire once per day per reminder, so a missed minute is retried later.
- **Database locked / won't open:** make sure only one copy of Momentum is
  running (tray icon included).
- **Reset everything:** quit the app, delete `%APPDATA%\Momentum\momentum.db`
  (or restore a backup), and start it again. The starter data is re-seeded
  only when the database is empty.
- **Startup problems:** check `%APPDATA%\Momentum\app.log`; the app also shows
  a dialog with the reason and the log path if startup fails.
