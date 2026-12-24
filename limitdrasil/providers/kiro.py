"""Kiro (AWS): asks the official CLI 3.x for its `/usage` report. Never reads credentials.

`/usage` is local only on the CLI's V2 engine. The V3 engine sends it to the model as a
prompt, which costs credits, so V2 is always named: a CLI without it refuses to start.
"""
import os
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

from .base import MONTH, Limit, Provider, ProviderError, run

ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
HEADER = re.compile(r"^Estimated Usage \| resets on (\S+)", re.M)
CREDITS = re.compile(r"^(\S.*?) \((\d+(?:\.\d+)?) of (\d+(?:\.\d+)?) covered in plan\)", re.M)


def parse_reset(text):
    """The report has a date but no time. Plan credits renew on the 1st at 00:00 UTC
    (kiro.dev/docs/billing/related-questions); for any other day the time is unknown."""
    try:
        day = datetime.strptime(text, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except ValueError:                 # "Unknown"
        return None
    return day.timestamp() if day.day == 1 else None


def parse_usage(text):
    """Return the plan limits, or None when the text is not a usage report."""
    text = ANSI.sub("", text).replace("\r", "")
    header = HEADER.search(text)
    if not header:
        return None
    # Pooled plans without a limit print "Credits (0.22 used)": no percentage can be known.
    return [Limit(min(100.0, 100 * float(used) / float(total)), MONTH, parse_reset(header[1]),
                  None if name == "Credits" else name)
            for name, used, total in CREDITS.findall(text) if float(total) > 0]


class Kiro(Provider):
    id = "kiro"
    name = "Kiro"
    url = "https://kiro.dev/docs/cli/installation/"
    interval = 1800                    # each check leaves a small empty session file in ~/.kiro
    experimental = True

    def command(self):
        found = shutil.which("kiro-cli")
        if found:
            return found
        folders = [Path.home() / ".local/bin", Path("/usr/local/bin")]
        for variable in ("LOCALAPPDATA", "ProgramFiles"):
            if os.environ.get(variable):
                folders.append(Path(os.environ[variable]) / "Kiro-Cli")
        for folder in folders:
            for name in ("kiro-cli.exe", "kiro-cli"):
                if (folder / name).is_file():
                    return str(folder / name)
        return None

    def available(self):
        return self.command() is not None

    def fetch(self):
        kiro = self.command()
        # 2.x can start a sign-in by itself, and a later major version may drop the V2 engine.
        version = run([kiro, "--version"], timeout=30)[1]
        if not re.match(r"kiro-cli 3\.", version.strip()):
            raise ProviderError("unsupported", retry=False)
        if run([kiro, "whoami"], timeout=30)[0] != 0:      # signed out
            raise ProviderError("no_limits")
        code, out = run([kiro, "chat", "--v2", "--no-interactive", "/usage"], timeout=90)
        if code != 0 or not out.strip():
            raise ProviderError("failed")
        limits = parse_usage(out)
        if limits is None:             # perhaps a model's answer: never ask such a version twice
            raise ProviderError("unsupported", retry=False)
        if not limits:
            raise ProviderError("no_limits")
        return limits
