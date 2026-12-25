import sys

# These tests import winreg and use the Task Scheduler.
collect_ignore = [] if sys.platform == "win32" else ["test_windows_integration.py"]
