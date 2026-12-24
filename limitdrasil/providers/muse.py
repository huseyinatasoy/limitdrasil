"""Muse Code (Meta): asks the official CLI for `muse usage --json`. Never reads credentials."""
import json
import os
import re
import shutil
from pathlib import Path

from .base import WEEK, Limit, Provider, ProviderError, run

FIRST_VERSION = (1, 4, 13)             # the first with `muse usage`
FIVE_HOURS = 300                       # Meta documents this window; the JSON does not repeat its length


def parse_usage(data):
    if data["schemaVersion"] != 1:
        raise ProviderError("unsupported")
    allowance = data.get("allowance") or {}     # null when Meta sent no usage, which is not the same as 0
    limits = []
    for key, minutes in (("window", FIVE_HOURS), ("weekly", WEEK)):
        block = allowance.get(key) or {}
        if block.get("usedPercent") is None:
            continue
        reset = block.get("resetsAtMs")
        limits.append(Limit(float(block["usedPercent"]), block.get("windowDurationMins") or minutes,
                            reset / 1000 if reset else None))
    return limits


def installed_binary(launcher):
    """The program behind Meta's `muse` launcher script, or None.

    The launcher is skipped because it can leave an updater running, download a
    missing program (400 MB) and open a sign-in page.
    """
    launcher = Path(launcher).resolve()
    try:
        version = (launcher.parent / ".muse-version").read_text(encoding="utf-8").strip()
    except (OSError, ValueError):
        version = ""
    for name in (f"muse-bin-{version}.exe", f"muse-bin-{version}"):
        if version and (launcher.parent / name).is_file():
            return str(launcher.parent / name)
    try:
        with open(launcher, "rb") as file:
            script = launcher.suffix.lower() in (".cmd", ".bat", ".ps1") or file.read(2) == b"#!"
    except OSError:
        return None
    return None if script else str(launcher)


class Muse(Provider):
    id = "muse"
    name = "Muse Code"
    url = "https://dev.meta.ai/docs/muse-code"
    interval = 900
    experimental = True

    def command(self):
        for path in (shutil.which("muse"),
                     Path(os.environ.get("LOCALAPPDATA") or "") / "Programs/muse/muse.cmd",
                     Path.home() / ".local/bin/muse"):
            binary = installed_binary(path) if path else None
            if binary:
                return binary
        return None

    def available(self):
        return self.command() is not None

    def fetch(self):
        muse = self.command()
        if not muse:                   # removed, or being updated right now
            raise ProviderError("failed")
        # Older versions may read "usage" as a prompt, which would cost quota.
        version = re.match(r"Muse Code (\d+)\.(\d+)\.(\d+)", run([muse, "--version"], timeout=60)[1].strip())
        if not version or tuple(map(int, version.groups())) < FIRST_VERSION:
            raise ProviderError("unsupported", retry=False)
        # "usage" must stay the first argument: after an option it is not read as a command.
        code, out = run([muse, "usage", "--json"], timeout=60)
        if code and not out.strip():   # signed out: the message goes to stderr
            raise ProviderError("no_limits")
        try:
            limits = parse_usage(json.loads(out))
        except (ValueError, KeyError, TypeError, AttributeError):
            raise ProviderError("failed")
        if not limits:
            raise ProviderError("no_limits")
        return limits
