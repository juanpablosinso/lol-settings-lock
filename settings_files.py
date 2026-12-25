"""Locking, backing up and restoring the League of Legends settings files.

"Locked" means the Windows read-only attribute is set on every file. This
module only touches files, it knows nothing about the tray icon or Windows APIs.
"""

import os
import shutil
import stat
from datetime import datetime
from pathlib import Path

SETTINGS_FILE_NAMES = ("game.cfg", "PersistedSettings.json")
MAX_BACKUPS = 10
BACKUP_NAME_FORMAT = "%Y-%m-%d_%H-%M-%S-%f"

LOCKED = "locked"
UNLOCKED = "unlocked"
PARTIAL = "partially locked"
MISSING = "files not found"


class SettingsFiles:
    def __init__(self, config_dir, backup_root):
        self.config_dir = Path(config_dir)
        self.backup_root = Path(backup_root)

    @property
    def paths(self):
        return [self.config_dir / name for name in SETTINGS_FILE_NAMES]

    def state(self):
        try:
            read_only = [not path.stat().st_mode & stat.S_IWRITE for path in self.paths]
        except OSError:
            return MISSING
        if all(read_only):
            return LOCKED
        return PARTIAL if any(read_only) else UNLOCKED

    def lock(self):
        """Locks first, so the game cannot change the files during the backup."""
        self._set_read_only(True)
        self.create_backup()

    def unlock(self):
        self._set_read_only(False)

    def _set_read_only(self, read_only):
        for path in self.paths:
            os.chmod(path, stat.S_IREAD if read_only else stat.S_IREAD | stat.S_IWRITE)

    def list_backups(self):
        """Returns the complete backup folders, newest first."""
        if not self.backup_root.is_dir():
            return []
        complete = [
            folder
            for folder in self.backup_root.iterdir()
            if _parse_backup_name(folder.name)
            and all((folder / name).is_file() for name in SETTINGS_FILE_NAMES)
        ]
        return sorted(complete, reverse=True)

    def create_backup(self):
        """Saves the current files unless the newest backup is identical.

        Several backups are kept on purpose: if the game resets the settings and
        they are locked afterwards, the good ones are still in an older backup.
        """
        backups = self.list_backups()
        if backups and _read_all(backups[0]) == _read_all(self.config_dir):
            return
        folder = self.backup_root / datetime.now().strftime(BACKUP_NAME_FORMAT)
        folder.mkdir(parents=True)
        for path in self.paths:
            shutil.copyfile(path, folder / path.name)
        for outdated in self.list_backups()[MAX_BACKUPS:]:
            shutil.rmtree(outdated)

    def restore_backup(self, folder):
        """Restores a backup, keeps the lock state and backs up the current files."""
        # Read first: backing up the current files may prune this very backup.
        contents = _read_all(folder)
        was_locked = self.state() == LOCKED
        self.create_backup()
        self.unlock()
        try:
            for path, content in zip(self.paths, contents, strict=True):
                path.write_bytes(content)
        finally:
            if was_locked:
                self._set_read_only(True)


def backup_label(folder):
    return _parse_backup_name(folder.name).strftime("%d.%m.%Y %H:%M:%S")


def _parse_backup_name(name):
    try:
        return datetime.strptime(name, BACKUP_NAME_FORMAT)
    except ValueError:
        return None


def _read_all(folder):
    return [(Path(folder) / name).read_bytes() for name in SETTINGS_FILE_NAMES]
