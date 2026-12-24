"""Grok Build (formerly Cursor): asks the official 2.x CLI for `grok usage --json`."""
import json
import os
import re
import shutil
from datetime import datetime
from pathlib import Path

from .base import MONTH, WEEK, Limit, Provider, ProviderError, run

MINUTES = {"weekly": WEEK, "monthly": MONTH}


def parse_usage(data):
    if data.get("status") != "ok" or data.get("partialFailure") or data.get("usedPercent") is None:
        return []
    reset = data.get("resetsAt")
    return [Limit(float(data["usedPercent"]), MINUTES.get(data.get("period")),
                  datetime.fromisoformat(reset.replace("Z", "+00:00")).timestamp() if reset else None)]


class Grok(Provider):
    id = "grok"
    name = "Grok (Cursor)"
    url = "https://docs.grok.com/build/cli/reference"
    interval = 600
    experimental = True

    def command(self):
        found = shutil.which("grok")
        if found:
            return found
        # Where the official installers put it on every system, unless GROK_HOME says otherwise.
        home = Path(os.environ.get("GROK_HOME") or Path.home() / ".grok")
        for name in ("grok.exe", "grok"):
            path = home / "bin" / name
            if path.is_file():
                return str(path)
        return None

    def available(self):
        return self.command() is not None

    def fetch(self):
        grok = self.command()
        # Older versions may read "usage" as a prompt, which would cost quota.
        # The very first start of the 300 MB program took 38 seconds in our test.
        version = run([grok, "--version"], timeout=90)[1]
        if not re.match(r"grok 2\.", version.strip()):
            raise ProviderError("unsupported", retry=False)
        # May start Grok's background service. Leave that to Grok: the user may have a window open on it.
        _, out = run([grok, "usage", "--json"], timeout=90)
        try:
            limits = parse_usage(json.loads(out))
        except (ValueError, TypeError, AttributeError):   # signed out: empty; managed by a team: plain text
            limits = []
        if not limits:
            raise ProviderError("no_limits")
        return limits
