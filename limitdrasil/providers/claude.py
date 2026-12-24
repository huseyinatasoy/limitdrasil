"""Claude: asks the user's own Claude Code for `/usage`. Never reads credentials."""
import json
import re
import shutil
from datetime import datetime, timedelta
from pathlib import Path

from .base import WEEK, Limit, Provider, ProviderError, run, vscode_extension_files

LINE = re.compile(r"^Current (session|week)(?: \(([^)]+)\))?: (\d+(?:\.\d+)?)% used(?:\s*·\s*resets (.+))?$")
MINUTES = {"session": 300, "week": WEEK}


def parse_reset(text, now=None):
    """'Dec 24, 2:40pm (Europe/Istanbul)' -> Unix seconds. The zone is the computer's own."""
    now = now or datetime.now()
    text = re.sub(r"\s*\([^)]*\)\s*$", "", text).strip()
    m = re.fullmatch(r"(?:([A-Za-z]{3}) (\d{1,2})(?:,| at) )?(\d{1,2})(?::(\d{2}))?\s*(am|pm)", text)
    if not m:
        return None
    month, day, hour, minute, half = m.groups()
    hour = int(hour) % 12 + (12 if half == "pm" else 0)
    try:
        if month:
            number = "jan feb mar apr may jun jul aug sep oct nov dec".split().index(month.lower()) + 1
            when = datetime(now.year, number, int(day), hour, int(minute or 0))
            if when < now - timedelta(days=180):      # December -> January
                when = when.replace(year=now.year + 1)
        else:
            when = now.replace(hour=hour, minute=int(minute or 0), second=0, microsecond=0)
            if when < now - timedelta(minutes=5):
                when += timedelta(days=1)
    except ValueError:
        return None
    return when.timestamp()


def parse_usage(text, now=None):
    limits = []
    for line in text.splitlines():
        m = LINE.match(line.strip())
        if m:
            window, detail, used, reset = m.groups()
            limits.append(Limit(float(used), MINUTES[window], parse_reset(reset, now) if reset else None,
                                None if detail == "all models" else detail))
    return limits


class Claude(Provider):
    id = "claude"
    name = "Claude"
    url = "https://code.claude.com/docs/en/setup"
    interval = 300

    def command(self):
        found = shutil.which("claude")
        if found:
            return found
        local = [p for p in (Path.home() / ".local/bin/claude.exe", Path.home() / ".local/bin/claude") if p.exists()]
        bundled = vscode_extension_files("anthropic.claude-code-*/resources/native-binary/claude*")
        return str(local[0]) if local else (bundled[0] if bundled else None)

    def available(self):
        return self.command() is not None

    def fetch(self):
        # No user settings or MCP servers: polling must not run the user's hooks, and starts faster.
        _, out = run([self.command(), "-p", "/usage", "--output-format", "json", "--no-session-persistence",
                      "--setting-sources", "", "--strict-mcp-config"], timeout=150)
        try:
            data = json.loads(out)
        except ValueError:
            raise ProviderError("failed")
        # A version without a local /usage would send it to the model as a prompt.
        # That costs the user quota, so never ask such a version twice.
        if data.get("num_turns") or data.get("total_cost_usd"):
            raise ProviderError("unsupported", retry=False)
        limits = parse_usage(data.get("result") or "")
        if not limits:
            raise ProviderError("no_limits")
        return limits
