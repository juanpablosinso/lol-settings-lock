import subprocess
import sys
import winreg

import pytest

import windows_integration as windows

TASK_NAME = "LoL Settings Lock Test"


@pytest.fixture(autouse=True)
def remove_task():
    yield
    subprocess.run(["schtasks", "/Delete", "/TN", TASK_NAME, "/F"], check=False)


def query_task_xml():
    command = ["schtasks", "/Query", "/TN", TASK_NAME, "/XML"]
    return subprocess.run(command, capture_output=True, encoding="oem", check=True).stdout


def test_autostart_round_trip():
    assert not windows.is_autostart_enabled(TASK_NAME)
    windows.set_autostart(TASK_NAME, True)
    assert windows.is_autostart_enabled(TASK_NAME)
    windows.set_autostart(TASK_NAME, False)
    assert not windows.is_autostart_enabled(TASK_NAME)


def test_task_has_lowest_priority_and_delay():
    windows.set_autostart(TASK_NAME, True)
    task_xml = query_task_xml()
    assert "<Priority>10</Priority>" in task_xml
    assert "<Delay>PT1M30S</Delay>" in task_xml


def test_disabled_task_counts_as_off():
    windows.set_autostart(TASK_NAME, True)
    subprocess.run(["schtasks", "/Change", "/TN", TASK_NAME, "/DISABLE"], check=True)
    assert not windows.is_autostart_enabled(TASK_NAME)


def test_path_with_special_characters(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", r"C:\Jürg & Söhne\LolSettingsLock.exe")
    windows.set_autostart(TASK_NAME, True)
    assert windows.is_autostart_enabled(TASK_NAME)


def test_moved_program_counts_as_off(monkeypatch):
    windows.set_autostart(TASK_NAME, True)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", r"C:\Elsewhere\LolSettingsLock.exe")
    assert not windows.is_autostart_enabled(TASK_NAME)


def test_failed_delete_is_reported():
    with pytest.raises(OSError):
        windows.set_autostart(TASK_NAME, False)


def test_legacy_run_key_is_replaced_by_the_task():
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, windows.LEGACY_RUN_KEY) as key:
        winreg.SetValueEx(key, TASK_NAME, 0, winreg.REG_SZ, "old.exe")
    assert windows.migrate_legacy_autostart(TASK_NAME)
    assert windows.is_autostart_enabled(TASK_NAME)
    assert not windows.migrate_legacy_autostart(TASK_NAME)


def test_second_instance_is_detected():
    name = "LolSettingsLockTest"
    assert windows.is_first_instance(name)
    assert not windows.is_first_instance(name)
