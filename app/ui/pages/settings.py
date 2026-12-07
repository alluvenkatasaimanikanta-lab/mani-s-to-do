"""Settings: appearance, notifications, startup, data and reminders."""
from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QFileDialog, QHBoxLayout, QLabel,
                               QLineEdit, QSpinBox, QVBoxLayout, QWidget)

from ...config import (APP_VERSION, BACKUP_DIR, DATA_DIR, DB_PATH, WEEKDAYS,
                       today)
from ...services import autostart, backup, export, seed
from ..dialogs import ColorPicker, ReminderDialog, ask_text, confirm
from ..theme import tokens
from ..widgets import (Card, Label, Label as Lbl, ToggleSwitch, ghost_button,
                       icon_button, primary_button)
from .base import BasePage, clear_layout


class SettingsPage(BasePage):
    def __init__(self, ctx):
        super().__init__(ctx, "Settings", "Make Momentum yours.")
        self.build()

    def refresh(self) -> None:
        self.build()

    # ---------------------------------------------------------------- build
    def build(self) -> None:
        t = tokens(self.ctx.theme, self.ctx.accent)
        clear_layout(self.body)

        # ------------------------------------------------------- appearance
        appearance = self._card("Appearance", "Theme, accent colour and identity")
        theme_combo = QComboBox()
        theme_combo.addItem("Dark", "dark")
        theme_combo.addItem("Light", "light")
        theme_combo.setCurrentIndex(0 if self.ctx.theme == "dark" else 1)
        theme_combo.currentIndexChanged.connect(self._change_theme)
        appearance.body().addWidget(self._row(
            "Theme", "Switch between the dark and light interface", theme_combo))

        picker = ColorPicker(self.ctx.accent)
        picker.changed.connect(self._change_accent)
        appearance.body().addWidget(self._row(
            "Accent colour", "Used across buttons, charts and highlights", picker))

        self.name_edit = QLineEdit(self.db.get_setting("user_name", ""))
        self.name_edit.setPlaceholderText("Your name")
        self.name_edit.setMaximumWidth(240)
        self.name_edit.editingFinished.connect(self._save_name)
        appearance.body().addWidget(self._row(
            "Your name", "Greets you on the dashboard", self.name_edit))
        self.body.addWidget(appearance)

        # ---------------------------------------------------- notifications
        notif = self._card("Notifications", "Windows toast alerts, even when minimised")
        self.notif_master = self._toggle("notifications", notif,
                                         "Enable notifications",
                                         "Habit, task and routine reminders")
        self.notif_habits = self._toggle("notify_habits", notif,
                                         "Habit reminders",
                                         "Alert when a habit is still open at its time")
        self.notif_tasks = self._toggle("notify_tasks", notif,
                                        "Task reminders",
                                        "Alert before a task deadline")
        self.notif_routines = self._toggle("notify_routines", notif,
                                           "Routine reminders",
                                           "Alert at each routine activity time")
        self.notif_sound = self._toggle("notify_sound", notif, "Notification sound",
                                        "Play a short system sound")
        lead = QSpinBox()
        lead.setRange(0, 240)
        lead.setSuffix(" min")
        lead.setValue(int(self.db.get_setting("reminder_lead_minutes", "30") or 30))
        lead.setMaximumWidth(110)
        lead.valueChanged.connect(
            lambda v: self.db.set_setting("reminder_lead_minutes", v))
        notif.body().addWidget(self._row(
            "Task lead time", "How early to warn about a deadline", lead))
        test = ghost_button("Send test notification", "bell", t.muted)
        test.clicked.connect(lambda: self.ctx.notify(
            "Momentum", "Notifications are working. This is what reminders look like."))
        notif.body().addWidget(self._row(
            "Test it", "Confirm Windows shows Momentum alerts", test))
        self.body.addWidget(notif)

        # ------------------------------------------------------------ startup
        startup = self._card("Startup & shortcuts",
                             "Launch with Windows and create shortcuts")
        self.startup_toggle = ToggleSwitch(autostart.is_enabled(), accent=self.ctx.accent)
        self.startup_toggle.toggled.connect(self._toggle_startup)
        startup.body().addWidget(self._row(
            "Start with Windows",
            "Runs minimised in the tray so reminders always fire",
            self.startup_toggle))
        shortcut = ghost_button("Create desktop shortcut", "plus", t.muted)
        shortcut.clicked.connect(self._make_shortcut)
        startup.body().addWidget(self._row(
            "Desktop shortcut", "Adds a Momentum icon to your desktop", shortcut))
        self.body.addWidget(startup)

        # --------------------------------------------------------------- data
        data = self._card("Data & backup", "Your data lives on this PC, offline")
        path_label = QLabel(str(DB_PATH))
        path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        path_label.setObjectName("Faint")
        data.body().addWidget(self._row(
            "Database", "SQLite file, saved automatically", path_label))

        actions = QWidget()
        al = QHBoxLayout(actions)
        al.setContentsMargins(0, 0, 0, 0)
        al.setSpacing(8)
        backup_btn = primary_button("Back up now", "download")
        backup_btn.clicked.connect(self._backup)
        restore_btn = ghost_button("Restore...", "restore", t.muted)
        restore_btn.clicked.connect(self._restore)
        open_btn = ghost_button("Open folder", "arrow-right", t.muted)
        open_btn.clicked.connect(self._open_folder)
        export_btn = ghost_button("Export CSV", "upload", t.muted)
        export_btn.clicked.connect(self._export)
        al.addWidget(backup_btn)
        al.addWidget(restore_btn)
        al.addWidget(open_btn)
        al.addWidget(export_btn)
        al.addStretch(1)
        data.body().addWidget(actions)

        backups = backup.list_backups()
        data.body().addWidget(Label(
            f"{len(backups)} backup{'s' if len(backups) != 1 else ''} stored in "
            f"{BACKUP_DIR}", "Faint", wrap=True))

        starter = ghost_button("Add starter habits", "spark", t.muted)
        starter.clicked.connect(self._add_starter)
        data.body().addWidget(self._row(
            "Starter pack", "Re-add the suggested habit list", starter))
        self.body.addWidget(data)

        # ---------------------------------------------------------- reminders
        reminders = self._card("Custom reminders", "One-off and repeating alerts")
        rows = self.db.reminders()
        if not rows:
            reminders.body().addWidget(Label("No custom reminders yet.", "Faint"))
        for reminder in rows:
            line = QHBoxLayout()
            line.setSpacing(8)
            toggle = ToggleSwitch(bool(reminder["enabled"]), accent=self.ctx.accent)
            toggle.toggled.connect(
                lambda checked, r=reminder: self._toggle_reminder(r, checked))
            line.addWidget(toggle)
            col = QVBoxLayout()
            col.setSpacing(0)
            col.addWidget(Label(reminder["title"], "SectionTitle"))
            repeat = reminder["repeat"]
            if repeat == "weekly":
                repeat = f"every {WEEKDAYS[int(reminder['weekday'] or 1) - 1]}"
            col.addWidget(Label(f"{reminder['time']} \u00b7 {repeat}", "Faint"))
            line.addLayout(col, 1)
            edit = icon_button("edit", t.muted, "Edit reminder", 15)
            edit.clicked.connect(lambda _=False, r=reminder: self._edit_reminder(r))
            line.addWidget(edit)
            delete = icon_button("trash", t.muted, "Delete reminder", 15)
            delete.clicked.connect(lambda _=False, r=reminder: self._delete_reminder(r))
            line.addWidget(delete)
            holder = QWidget()
            holder.setLayout(line)
            reminders.body().addWidget(holder)
        add = primary_button("New reminder", "plus")
        add.clicked.connect(self._new_reminder)
        reminders.body().addWidget(self._row(
            "Add an alert", "Example: review your day at 21:00", add))
        self.body.addWidget(reminders)

        # -------------------------------------------------------- preferences
        prefs = self._card("Preferences", "Small behaviours")
        self.tray_toggle = ToggleSwitch(self.db.get_bool("close_to_tray", True),
                                        accent=self.ctx.accent)
        self.tray_toggle.toggled.connect(
            lambda v: self.db.set_setting("close_to_tray", "1" if v else "0"))
        prefs.body().addWidget(self._row(
            "Keep running in the tray",
            "Closing the window keeps reminders active", self.tray_toggle))
        self.body.addWidget(prefs)

        # -------------------------------------------------------------- about
        about = self._card("About", "Momentum habit tracker")
        about.body().addWidget(Label(
            f"Version {APP_VERSION} \u00b7 Python + PySide6 + SQLite + Matplotlib",
            "Muted", wrap=True))
        about.body().addWidget(Label(
            f"All data is stored locally at {DATA_DIR}. No account, no cloud, "
            "no internet required.", "Faint", wrap=True))
        self.body.addWidget(about)
        self.body.addStretch(1)

    # -------------------------------------------------------------- helpers
    def _card(self, title: str, subtitle: str) -> Card:
        card = Card(padding=18, spacing=10)
        card.body().addWidget(Label(title, "CardTitle"))
        card.body().addWidget(Label(subtitle, "CardSubtitle"))
        card.body().addWidget(self._divider())
        return card

    def _divider(self) -> QWidget:
        from PySide6.QtWidgets import QFrame
        line = QFrame()
        line.setProperty("role", "divider")
        line.setFixedHeight(1)
        return line

    def _row(self, title: str, subtitle: str, control: QWidget) -> QWidget:
        holder = QWidget()
        row = QHBoxLayout(holder)
        row.setContentsMargins(0, 4, 0, 4)
        row.setSpacing(12)
        col = QVBoxLayout()
        col.setSpacing(1)
        col.addWidget(Label(title, "SectionTitle"))
        if subtitle:
            col.addWidget(Label(subtitle, "Faint", wrap=True))
        row.addLayout(col, 1)
        row.addWidget(control, 0, Qt.AlignmentFlag.AlignVCenter)
        return holder

    def _toggle(self, key: str, card: Card, title: str, subtitle: str) -> ToggleSwitch:
        switch = ToggleSwitch(self.db.get_bool(key, True), accent=self.ctx.accent)
        switch.toggled.connect(lambda v, k=key: self._save_toggle(k, v))
        card.body().addWidget(self._row(title, subtitle, switch))
        return switch

    def _save_toggle(self, key: str, value: bool) -> None:
        self.db.set_setting(key, "1" if value else "0")
        from ...services.notifications import notifier
        notifier.enabled = self.db.get_bool("notifications", True)
        notifier.sound = self.db.get_bool("notify_sound", True)

    # ------------------------------------------------------------- handlers
    def _change_theme(self, index: int) -> None:
        theme = "dark" if index == 0 else "light"
        self.ctx.set_theme(theme)
        self.ctx.appearance_changed.emit()

    def _change_accent(self, color: str) -> None:
        self.ctx.set_accent(color)
        self.ctx.appearance_changed.emit()

    def _save_name(self) -> None:
        self.db.set_setting("user_name", self.name_edit.text().strip())
        self.ctx.data_changed.emit()

    def _toggle_startup(self, enabled: bool) -> None:
        ok = autostart.set_enabled(enabled)
        self.db.set_setting("start_with_windows", "1" if enabled else "0")
        if enabled and not ok:
            self.ctx.notify("Could not enable startup",
                            "Windows blocked the registry entry.")

    def _make_shortcut(self) -> None:
        path = autostart.create_desktop_shortcut()
        if path:
            self.ctx.notify("Shortcut created", path)
        else:
            self.ctx.notify("Shortcut not created",
                            "The desktop folder could not be written to.")

    def _backup(self) -> None:
        try:
            path = backup.create_backup(self.db, "manual")
            self.ctx.notify("Backup created", str(path))
        except Exception as exc:  # surface the real error
            self.ctx.notify("Backup failed", str(exc))
        self.refresh()

    def _restore(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose a backup", str(BACKUP_DIR), "SQLite database (*.db)")
        if not path:
            return
        if confirm(self, "Restore backup",
                   "Replace all current data with this backup? A safety copy of "
                   "your current database will be kept.", "Restore"):
            self.ctx.restore_requested.emit(path)

    def _open_folder(self) -> None:
        try:
            os.startfile(str(DATA_DIR))  # noqa: S606 - Windows shell
        except Exception:
            self.ctx.notify("Folder", str(DATA_DIR))

    def _export(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Export CSV to",
                                                  str(DATA_DIR))
        if not folder:
            return
        out = export.export_all(self.db, folder)
        self.ctx.notify("Data exported", str(out))

    def _add_starter(self) -> None:
        added = seed.add_starter_habits(self.db)
        self.ctx.refresh()
        self.ctx.notify("Starter habits", f"{added} habit(s) added.")

    def _toggle_reminder(self, reminder, checked: bool) -> None:
        self.db.update_reminder(reminder["id"], {"enabled": 1 if checked else 0})

    def _new_reminder(self) -> None:
        if ReminderDialog(self.ctx, parent=self.window()).exec():
            self.refresh()

    def _edit_reminder(self, reminder) -> None:
        if ReminderDialog(self.ctx, reminder=dict(reminder),
                          parent=self.window()).exec():
            self.refresh()

    def _delete_reminder(self, reminder) -> None:
        if confirm(self, "Delete reminder", f"Delete \u201c{reminder['title']}\u201d?"):
            self.db.delete_reminder(reminder["id"])
            self.refresh()
