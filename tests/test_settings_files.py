import stat

import pytest

import settings_files
from settings_files import LOCKED, MISSING, PARTIAL, UNLOCKED, SettingsFiles


@pytest.fixture
def files(tmp_path):
    config_dir = tmp_path / "Config"
    config_dir.mkdir()
    settings = SettingsFiles(config_dir, tmp_path / "backups")
    write_settings(settings, "original")
    yield settings
    for path in settings.paths:
        if path.exists():
            path.chmod(stat.S_IREAD | stat.S_IWRITE)


def write_settings(settings, text):
    for path in settings.paths:
        path.write_text(text)


def read_settings(settings):
    return [path.read_text() for path in settings.paths]


def test_lock_and_unlock(files):
    assert files.state() == UNLOCKED
    files.lock()
    assert files.state() == LOCKED
    files.unlock()
    assert files.state() == UNLOCKED


def test_one_locked_file_is_partial(files):
    files.paths[0].chmod(stat.S_IREAD)
    assert files.state() == PARTIAL
    files.lock()
    assert files.state() == LOCKED


def test_missing_file(files):
    files.paths[0].unlink()
    assert files.state() == MISSING
    with pytest.raises(FileNotFoundError):
        files.lock()


def test_identical_settings_are_backed_up_once(files):
    files.lock()
    files.unlock()
    files.lock()
    assert len(files.list_backups()) == 1


def test_good_settings_survive_locking_after_a_reset(files):
    files.lock()
    files.unlock()
    write_settings(files, "reset by the game")
    files.lock()

    newest, good = files.list_backups()
    files.restore_backup(good)

    assert read_settings(files) == ["original", "original"]
    assert files.state() == LOCKED


def test_restore_keeps_unlocked_state_and_saves_current_files(files):
    files.create_backup()
    write_settings(files, "newer")
    files.restore_backup(files.list_backups()[0])
    assert files.state() == UNLOCKED
    assert len(files.list_backups()) == 2


def test_oldest_backup_can_be_restored_even_when_it_gets_pruned(files, monkeypatch):
    monkeypatch.setattr(settings_files, "MAX_BACKUPS", 2)
    files.create_backup()
    write_settings(files, "second")
    files.create_backup()
    write_settings(files, "third")

    files.restore_backup(files.list_backups()[-1])

    assert read_settings(files) == ["original", "original"]
    assert len(files.list_backups()) == 2


def test_foreign_and_incomplete_folders_are_ignored(files):
    (files.backup_root / "my own folder").mkdir(parents=True)
    (files.backup_root / "2026-01-01_00-00-00-000000").mkdir()
    assert files.list_backups() == []
