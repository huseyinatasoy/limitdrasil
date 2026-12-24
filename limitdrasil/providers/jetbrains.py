"""JetBrains AI (AI Assistant, Junie): asks the official Air CLI for `air limit --json`.

The quota file that JetBrains IDEs keep (AIAssistantQuotaManager2.xml) is not used:
it can be weeks old, and IDEs from 2026.3 on no longer fill it.
"""
import json
import math
import re
import shutil
import sys
import time
from pathlib import Path

from .base import Limit, Provider, ProviderError, run


def number(value):
    """Amounts arrive as numbers or as text such as "19.92"."""
    value = float(value)
    if not math.isfinite(value) or value < 0:
        raise ValueError(value)
    return value


def parse_limit(data, now=None):
    now = time.time() if now is None else now
    if data.get("managed"):                          # set by a company server, no numbers
        return []
    quota = data.get("tariff_quota")
    if quota:                                        # the recurring credits, without bought top-ups
        total = number(quota["maximum"])
        used = total - number(quota["available"])
    elif data.get("top_up_quota") or data.get("max_dollars") is None or data.get("used_dollars") is None:
        return []
    else:                                            # AI credits, despite the field names
        total, used = number(data["max_dollars"]), number(data["used_dollars"])
    if not total:
        return []
    start, end = (number(data.get(key) or 0) / 1000 for key in ("refill_last", "refill_next"))
    if end and end <= now:                           # an answer from before the refill
        return []
    minutes = round((end - start) / 60) if start and end > start else None
    return [Limit(min(100.0, max(0.0, round(used / total * 100, 1))), minutes, end or None)]


class JetBrains(Provider):
    id = "jetbrains"
    name = "JetBrains AI"
    url = "https://www.jetbrains.com/help/air/cli-setup.html"
    interval = 600
    experimental = True

    def command(self):
        # The installer's folder comes first: other tools are called "air" too.
        path = Path.home() / ".local/bin" / ("air.exe" if sys.platform == "win32" else "air")
        return str(path) if path.is_file() else shutil.which("air")

    def available(self):
        return self.command() is not None

    def fetch(self):
        air = self.command()
        version = re.match(r"air (\d+)\.\d+\.\d+\S* \(commit:", run([air, "--version"], timeout=30)[1].strip())
        if not version or int(version[1]) < 3:       # another "air", or a version we do not know
            raise ProviderError("unsupported", retry=False)
        code, out = run([air, "limit", "--json"], timeout=45)
        if code:                                     # signed out, or no connection
            raise ProviderError("no_limits")
        try:
            limits = parse_limit(json.loads(out))
        except (ValueError, KeyError, TypeError, AttributeError):
            raise ProviderError("failed")
        if not limits:
            raise ProviderError("no_limits")
        return limits
