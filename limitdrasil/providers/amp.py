"""Amp: asks the user's own Amp CLI for `amp usage`. Never reads credentials."""
import os
import re
import shutil
from pathlib import Path

from .base import MONTH, Limit, Provider, ProviderError, run

# The Amp server writes this text, so it can change without a new CLI version.
FREE = re.compile(r"Amp Free: (\d+(?:\.\d+)?)% remaining today \(resets daily\)")
TIER = re.compile(r"Amp .+ Tier: agent usage \$([\d,.]*\d) of \$([\d,.]*\d) remaining")
TIER_ORB = re.compile(r"\borb usage ([\d,.]*\d)h of ([\d,.]*\d)h\b.* remaining")
SUBSCRIPTION = re.compile(r"(?:Amp .+ Subscription|Subscription .+): (\d+(?:\.\d+)?)% other usage"
                          r"(?: and (\d+(?:\.\d+)?)% orb usage)? remaining")
FIRST_WITH_USAGE = 1769475359        # 27 January 2026; the version number holds the build time


def spent(remaining, total="100"):
    """Percent used, or None when there is no allowance."""
    remaining, total = float(remaining.replace(",", "")), float(total.replace(",", ""))
    return min(100.0, max(0.0, 100 - remaining / total * 100)) if total else None


def parse_usage(text):
    """Allowances only: paid credits have no limit to compare with.

    Amp gives the day a billing period ends but not the time, so there is no reset time.
    """
    found = []
    for line in text.replace("**", "").splitlines():
        line = line.strip()
        if m := TIER.match(line):
            found.append((spent(*m.groups()), MONTH, "Agent"))
            if orb := TIER_ORB.search(line):
                found.append((spent(*orb.groups()), MONTH, "Orb"))
        elif m := SUBSCRIPTION.match(line):
            found.append((spent(m[1]), MONTH, "Agent"))
            if m[2]:
                found.append((spent(m[2]), MONTH, "Orb"))
        elif m := FREE.match(line):
            found.append((spent(m[1]), 1440, "Free"))
    return [Limit(used, minutes, None, detail) for used, minutes, detail in found if used is not None]


class Amp(Provider):
    id = "amp"
    name = "Amp"
    url = "https://ampcode.com/docs/cli"
    interval = 900
    experimental = True
    checked = False

    def command(self):
        # The installer's own folder first: other programs are called "amp" too.
        folder = Path(os.environ.get("AMP_HOME") or Path.home() / ".amp") / "bin"
        for path in (folder / "amp.exe", folder / "amp"):
            if path.is_file():
                return str(path)
        return shutil.which("amp") or shutil.which("amp", path=str(Path.home() / ".local/bin"))

    def available(self):
        return self.command() is not None

    def fetch(self):
        amp = self.command()
        if not self.checked:
            # Older versions may read "usage" as a prompt, which would cost credits.
            version = re.match(r"0\.0\.(\d{10})-", run([amp, "--version"], timeout=90)[1].strip())
            if not version or int(version[1]) < FIRST_WITH_USAGE:
                raise ProviderError("unsupported", retry=False)
            self.checked = True
        code, out = run([amp, "usage"], timeout=90)
        limits = parse_usage(out) if code == 0 else []
        if not limits:               # signed out, pay-as-you-go or Enterprise
            raise ProviderError("no_limits")
        return limits
