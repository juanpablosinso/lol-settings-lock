"""Windows specific parts: autostart, process priority, single instance, error box."""

import ctypes
import os
import subprocess
import sys
import tempfile
import winreg
from pathlib import Path
from xml.etree import ElementTree
from xml.sax.saxutils import escape

LEGACY_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
TASK_NAMESPACE = "{http://schemas.microsoft.com/windows/2004/02/mit/task}"
# Priority 10 is the lowest one. The delay lets other autostart programs go first.
TASK_XML = """<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <Triggers>
    <LogonTrigger>
      <Enabled>true</Enabled>
      <UserId>{user}</UserId>
      <Delay>PT1M30S</Delay>
    </LogonTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <UserId>{user}</UserId>
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <Priority>10</Priority>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>{command}</Command>
      <Arguments>{arguments}</Arguments>
    </Exec>
  </Actions>
</Task>
"""

NORMAL_PRIORITY_CLASS = 0x20
ERROR_ALREADY_EXISTS = 183
MB_ICONERROR = 0x10

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
kernel32.GetCurrentProcess.restype = ctypes.c_void_p
kernel32.SetPriorityClass.argtypes = (ctypes.c_void_p, ctypes.c_uint32)


def autostart_command():
    """Returns the program and its arguments."""
    if getattr(sys, "frozen", False):  # running as the PyInstaller EXE
        return sys.executable, ""
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    return str(pythonw), subprocess.list2cmdline([str(Path(sys.argv[0]).resolve())])


def is_autostart_enabled(task_name):
    """False as well if the task points to an old location of the program."""
    result = _run_schtasks("/Query", "/TN", task_name, "/XML")
    if result.returncode != 0:
        return False
    # The header claims UTF-16, but schtasks writes the console encoding to a pipe.
    task = ElementTree.fromstring(result.stdout.partition("?>")[2])
    command = task.findtext(f".//{TASK_NAMESPACE}Command")
    enabled = task.findtext(f"{TASK_NAMESPACE}Settings/{TASK_NAMESPACE}Enabled", "true")
    return enabled == "true" and command == autostart_command()[0]


def set_autostart(task_name, enabled):
    """Uses the Task Scheduler, the registry Run key supports no priority or delay."""
    if enabled:
        _create_autostart_task(task_name)
    else:
        _check(_run_schtasks("/Delete", "/TN", task_name, "/F"))


def _create_autostart_task(task_name):
    command, arguments = autostart_command()
    task_xml = TASK_XML.format(
        user=escape(f"{os.environ['USERDOMAIN']}\\{os.environ['USERNAME']}"),
        command=escape(command),
        arguments=escape(arguments),
    )
    with tempfile.TemporaryDirectory() as folder:
        xml_file = Path(folder) / "task.xml"
        xml_file.write_text(task_xml, encoding="utf-16")
        _check(_run_schtasks("/Create", "/TN", task_name, "/XML", str(xml_file), "/F"))


def _run_schtasks(*arguments):
    return subprocess.run(
        ["schtasks", *arguments],
        capture_output=True,
        encoding="oem",
        errors="replace",
        creationflags=subprocess.CREATE_NO_WINDOW,
        check=False,
    )


def _check(result):
    if result.returncode != 0:
        raise OSError(result.stderr.strip() or f"schtasks exit code {result.returncode}")


def migrate_legacy_autostart(app_name):
    """Replaces the Run key entry of version 1.0.0. Returns True if there was one."""
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, LEGACY_RUN_KEY, access=winreg.KEY_READ | winreg.KEY_WRITE
        ) as key:
            winreg.QueryValueEx(key, app_name)
            set_autostart(app_name, True)
            winreg.DeleteValue(key, app_name)
    except FileNotFoundError:
        return False
    return True


def use_normal_priority():
    """The autostart task starts the program with the lowest priority."""
    kernel32.SetPriorityClass(kernel32.GetCurrentProcess(), NORMAL_PRIORITY_CLASS)


def is_first_instance(app_name):
    """The mutex stays open until the process ends."""
    kernel32.CreateMutexW(None, False, f"Local\\{app_name}")
    return ctypes.get_last_error() != ERROR_ALREADY_EXISTS


def show_error(app_name, message):
    user32.MessageBoxW(None, message, app_name, MB_ICONERROR)
