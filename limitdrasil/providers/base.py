"""What every provider shares: the data it returns and how it runs a CLI."""
import os
import signal
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from typing import Optional

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
WEEK, MONTH = 10080, 43200           # window lengths in minutes


@dataclass(frozen=True)
class Limit:
    used: float                        # percent used, 0-100
    minutes: Optional[int] = None      # window length: 300 = 5 hours, 10080 = a week
    resets_at: Optional[float] = None  # Unix seconds
    detail: Optional[str] = None       # e.g. a model name, when the limit covers only that


class ProviderError(Exception):
    """code is one of: failed, unsupported, no_limits (see i18n.py)."""

    def __init__(self, code="failed", retry=True):
        super().__init__(code)
        self.code = code
        self.retry = retry             # False: do not poll again until restart


class Provider:
    id = ""
    name = ""
    url = ""                           # install page, opened from the menu when the tool is missing
    interval = 300                     # seconds between polls
    experimental = False               # True: labelled as such in the widget and its menu

    def available(self) -> bool:
        """True when the tool is installed. Must be quick."""
        raise NotImplementedError

    def fetch(self) -> list:
        """Return a list of Limit, or raise ProviderError."""
        raise NotImplementedError


def start(command, **options):
    """Start a command-line tool: no console window, neutral folder, its own process group."""
    env = dict(os.environ)
    if getattr(sys, "frozen", False) and sys.platform != "win32":
        # PyInstaller points this at our bundled libraries; the tool needs the system's
        original = env.pop("LD_LIBRARY_PATH_ORIG", None)
        env.pop("LD_LIBRARY_PATH", None)
        if original:
            env["LD_LIBRARY_PATH"] = original
    return subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env,
                            cwd=tempfile.gettempdir(), creationflags=NO_WINDOW,
                            start_new_session=sys.platform != "win32", **options)


def run(command, timeout):
    """Run a tool to its end and return (exit code, output)."""
    proc = start(command, stdin=subprocess.DEVNULL, encoding="utf-8", errors="replace")
    try:
        out, _ = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        kill_tree(proc)
        proc.communicate()
        raise ProviderError("failed")
    return proc.returncode, out


def kill_tree(proc):
    """Stop a process we started, including children of a .cmd launcher."""
    if proc.poll() is not None:
        return
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
    else:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def vscode_extension_files(pattern):
    """Find a file bundled in a VS Code extension, newest first."""
    from pathlib import Path
    root = Path.home() / ".vscode" / "extensions"
    return [str(p) for p in sorted(root.glob(pattern), key=os.path.getmtime, reverse=True)]
