"""LoL Settings Lock: tray toggle that write-protects the LoL settings files.

Left-click the tray icon to lock or unlock. See README.md.
"""

import json
import os
import threading
import time
from pathlib import Path

import pystray
from PIL import Image, ImageDraw

import settings_files
import windows_integration as windows

APP_NAME = "LoL Settings Lock"
APP_DIR = Path(os.environ["APPDATA"]) / "LolSettingsLock"
CONFIG_FILE = APP_DIR / "config.json"
DEFAULT_CONFIG = {"config_dir": "C:/Riot Games/League of Legends/Config"}
STATE_POLL_SECONDS = 2
MAX_NOTIFICATION_LENGTH = 255  # Windows limit

ICON_COLORS = {
    settings_files.LOCKED: "#2ECC71",
    settings_files.UNLOCKED: "#F39C12",
    settings_files.PARTIAL: "#E74C3C",
    settings_files.MISSING: "#7F8C8D",
}


def load_config():
    if not CONFIG_FILE.exists():
        APP_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_FILE.write_text(json.dumps(DEFAULT_CONFIG, indent=2), encoding="utf-8")
    # utf-8-sig: some editors save the file with a byte order mark
    return DEFAULT_CONFIG | json.loads(CONFIG_FILE.read_text(encoding="utf-8-sig"))


def draw_icon(state):
    """Padlock: closed when locked, open shackle otherwise."""
    image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    color = ICON_COLORS[state]
    left = 16 if state == settings_files.LOCKED else 30
    draw.arc((left, 4, left + 32, 44), 180, 360, fill=color, width=7)
    draw.rectangle((left, 23, left + 6, 32), fill=color)
    if state == settings_files.LOCKED:
        draw.rectangle((left + 26, 23, left + 32, 32), fill=color)
    draw.rounded_rectangle((8, 30, 56, 62), radius=6, fill=color)
    draw.ellipse((27, 40, 37, 50), fill="#1E1E1E")
    return image


class TrayApp:
    def __init__(self, config):
        self.files = settings_files.SettingsFiles(config["config_dir"], APP_DIR / "backups")
        self.action_lock = threading.Lock()  # tray, startup and polling use different threads
        self.shown_state = self.files.state()
        self.autostart_enabled = windows.is_autostart_enabled(APP_NAME)
        self.icon = pystray.Icon(
            "lol_settings_lock",
            draw_icon(self.shown_state),
            self._title(),
            menu=pystray.Menu(self._menu_items),
        )

    def run(self):
        self.icon.run(setup=self._on_ready)

    def _on_ready(self, icon):
        icon.visible = True
        threading.Thread(target=self._poll_state, daemon=True).start()
        self._perform(self._migrate_legacy_autostart)
        if self.shown_state == settings_files.MISSING:
            self._notify(f"Settings files not found in {self.files.config_dir}")
        elif not self.files.list_backups():
            self.create_first_backup()
        windows.use_normal_priority()

    # --- actions -----------------------------------------------------------

    # Each action returns the message to show, if any, and runs while action_lock is held.

    def toggle(self):
        def action():
            if self.files.state() == settings_files.LOCKED:
                self.files.unlock()
                return "Unlocked. LoL can save your changes now."
            self.files.lock()
            return "Locked. LoL can no longer change your settings."

        self._perform(action)

    def restore(self, folder):
        def action():
            self.files.restore_backup(folder)
            return f"Backup {settings_files.backup_label(folder)} restored."

        self._perform(action)

    def toggle_autostart(self):
        def action():
            windows.set_autostart(APP_NAME, not self.autostart_enabled)
            self.autostart_enabled = not self.autostart_enabled
            return f"Start with Windows is {'on' if self.autostart_enabled else 'off'}."

        self._perform(action)

    def create_first_backup(self):
        def action():
            self.files.create_backup()
            return f"Running. Settings are {self.files.state()}, first backup created."

        self._perform(action)

    def _migrate_legacy_autostart(self):
        if not windows.migrate_legacy_autostart(APP_NAME):
            return None
        self.autostart_enabled = True
        return "Start with Windows now uses the Task Scheduler."

    def _perform(self, action):
        with self.action_lock:
            try:
                message = action()
            except OSError as error:
                message = f"Failed: {error}"
        self._refresh()
        if message:
            self._notify(message)

    # --- background threads ------------------------------------------------

    def _poll_state(self):
        """Keeps the icon correct if the attributes are changed elsewhere."""
        while True:
            time.sleep(STATE_POLL_SECONDS)
            with self.action_lock:
                changed = self.files.state() != self.shown_state
            if changed:
                self._refresh()

    # --- display -----------------------------------------------------------

    def _title(self):
        return f"{APP_NAME}: {self.shown_state}"

    def _refresh(self):
        self.shown_state = self.files.state()
        self.icon.icon = draw_icon(self.shown_state)
        self.icon.title = self._title()
        self.icon.update_menu()

    def _notify(self, message):
        self.icon.notify(message[:MAX_NOTIFICATION_LENGTH], APP_NAME)

    def _menu_items(self):
        locked = self.shown_state == settings_files.LOCKED
        available = self.shown_state != settings_files.MISSING
        backup_items = [
            pystray.MenuItem(settings_files.backup_label(folder), self._restore_action(folder))
            for folder in self.files.list_backups()
        ]
        return (
            pystray.MenuItem(
                "Unlock settings" if locked else "Lock settings",
                lambda: self.toggle(),
                default=True,
                enabled=available,
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                "Restore backup",
                pystray.Menu(*backup_items) if backup_items else None,
                enabled=available and bool(backup_items),
            ),
            pystray.MenuItem(
                "Start with Windows",
                lambda: self.toggle_autostart(),
                checked=lambda item: self.autostart_enabled,
            ),
            pystray.MenuItem("Open config and backups", lambda: os.startfile(APP_DIR)),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit", lambda: self.icon.stop()),
        )

    def _restore_action(self, folder):
        return lambda: self.restore(folder)


def main():
    if not windows.is_first_instance(APP_NAME):
        return
    try:
        config = load_config()
    except (OSError, ValueError, TypeError) as error:
        windows.show_error(APP_NAME, f"Cannot read {CONFIG_FILE}\n\n{error}")
        return
    TrayApp(config).run()


if __name__ == "__main__":
    main()
