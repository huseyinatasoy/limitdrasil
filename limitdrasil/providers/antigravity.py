"""Antigravity (Gemini and other models): asks the official CLI for `agy usage --json`.

Google documents the command, but does not formally approve
third-party programs that call it. Poll rarely.
Needs 1.5.28 or later, the first version with `agy login --status`.
Do not wrap it in `conhost.exe --headless`: that loses the output and the exit code.
"""
import json
import os
import shutil
from datetime import datetime
from pathlib import Path

from .base import WEEK, Limit, Provider, ProviderError, run

TIMEOUT = 150                          # seconds; a start took over a minute on a PC low on memory
MINUTES = {"5h": 300, "weekly": WEEK}


def parse_usage(data):
    limits = []
    for group in data["command"]["data"].get("groups") or ():
        for bucket in group.get("buckets") or ():
            left = bucket.get("remaining_fraction")
            if left is None:           # unknown, which is not the same as 0
                continue
            reset = bucket.get("reset_time")
            limits.append(Limit(round((1 - left) * 100, 1), MINUTES.get(bucket.get("window")),
                                datetime.fromisoformat(reset.replace("Z", "+00:00")).timestamp() if reset else None,
                                group.get("name")))
    return limits


class Antigravity(Provider):
    id = "antigravity"
    name = "Antigravity"
    url = "https://antigravity.google/docs/cli/install"
    interval = 900
    experimental = True

    def command(self):
        found = shutil.which("agy")
        if found:
            return found
        for path in (Path(os.environ.get("LOCALAPPDATA") or "") / "agy/bin/agy.exe", Path.home() / ".local/bin/agy"):
            if path.is_file():
                return str(path)
        return None

    def available(self):
        return self.command() is not None

    def fetch(self):
        agy = self.command()
        # Checked first so that a background poll can never open a sign-in page.
        if run([agy, "login", "--status"], timeout=TIMEOUT)[0] != 0:
            raise ProviderError("no_limits")
        code, out = run([agy, "usage", "--json"], timeout=TIMEOUT)
        try:
            limits = parse_usage(json.loads(out))
        except (ValueError, KeyError, TypeError, AttributeError):
            raise ProviderError("unsupported" if code else "failed")
        if not limits:
            raise ProviderError("no_limits")
        return limits
