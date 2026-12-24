"""GitHub Copilot: asks the official Copilot CLI over its own JSON-RPC (account.getQuota)."""
import json
import os
import re
import shutil
import subprocess
import threading
from datetime import datetime, timezone
from pathlib import Path

from .base import MONTH, WEEK, Limit, Provider, ProviderError, kill_tree, start

NAMES = {"premium_interactions": None, "chat": "Chat", "completions": "Completions"}


def next_month(now):
    """Monthly allowances reset on the 1st at 00:00 UTC. The CLI's own resetDate is wrong
    (github/copilot-cli issue 4504), so it is not used."""
    year, month = (now.year + 1, 1) if now.month == 12 else (now.year, now.month + 1)
    return datetime(year, month, 1, tzinfo=timezone.utc).timestamp()


def window_minutes(text):
    m = re.fullmatch(r"P(?:(\d+)([MWD])|T(\d+)H)", text or "")
    if not m:
        return None
    if m[3]:
        return int(m[3]) * 60
    return int(m[1]) * {"M": MONTH, "W": WEEK, "D": 1440}[m[2]]


def parse_quota(result, now=None):
    now = now or datetime.now(timezone.utc)
    limits = []
    for meter in result.get("meters") or ():             # announced newer format
        if meter.get("unlimited") or meter.get("percentRemaining") is None:
            continue
        reset = meter.get("resetsAt")
        limits.append(Limit(100 - meter["percentRemaining"], window_minutes(meter.get("windowDuration")),
                            datetime.fromisoformat(reset.replace("Z", "+00:00")).timestamp() if reset else None))
    if limits:
        return limits
    for key, quota in (result.get("quotaSnapshots") or {}).items():
        if quota.get("isUnlimitedEntitlement") or quota.get("remainingPercentage") is None:
            continue
        limits.append(Limit(100 - quota["remainingPercentage"], MONTH, next_month(now), NAMES.get(key, key)))
    return limits


def write_message(stream, message):
    body = json.dumps(message).encode()
    stream.write(b"Content-Length: %d\r\n\r\n" % len(body) + body)
    stream.flush()


def read_message(stream):
    length = None
    while True:
        line = stream.readline()
        if not line:
            raise ProviderError("failed")
        if line in (b"\r\n", b"\n"):
            if length is not None:
                return json.loads(stream.read(length))
        elif line.lower().startswith(b"content-length:"):
            length = int(line.split(b":")[1])


def quota_error(error):
    """Every failure has the same code (-32603); only the text tells a sign-in problem apart."""
    text = str(error.get("message")).lower()
    return ProviderError("no_limits" if "authenticat" in text or "credential" in text else "failed")


class Copilot(Provider):
    id = "copilot"
    name = "GitHub Copilot"
    url = "https://github.com/github/copilot-cli"
    interval = 600
    experimental = True

    def command(self):
        found = shutil.which("copilot")
        if found:
            return found
        # where `gh copilot` downloads it
        for path in (Path(os.environ.get("LOCALAPPDATA") or "") / "GitHub CLI/copilot/copilot.exe",
                     Path.home() / ".local/share/gh/copilot/copilot"):
            if path.is_file():
                return str(path)
        return None

    def available(self):
        return self.command() is not None

    def fetch(self):
        # A new process every time: a running one keeps returning its first answer.
        proc = start([self.command(), "--headless", "--no-auto-update", "--log-level", "error", "--stdio"],
                     stdin=subprocess.PIPE)
        # Usually seconds, but the first run of each version unpacks about 300 MB first.
        timer = threading.Timer(180, kill_tree, [proc])
        timer.start()
        try:
            for number, method in ((1, "connect"), (2, "account.getQuota")):
                write_message(proc.stdin, {"jsonrpc": "2.0", "id": number, "method": method, "params": {}})
                while True:
                    message = read_message(proc.stdout)
                    if message.get("id") == number and "method" not in message:
                        break
                if "error" in message:
                    raise quota_error(message["error"]) if number == 2 else ProviderError("unsupported")
            limits = parse_quota(message["result"])
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            raise ProviderError("failed")
        finally:
            timer.cancel()
            try:
                proc.stdin.close()             # it exits by itself; a kill leaves its lock files behind
                proc.wait(10)
            except (OSError, subprocess.TimeoutExpired):
                pass
            kill_tree(proc)
            proc.wait()
            proc.stdout.close()
        if not limits:
            raise ProviderError("no_limits")
        return limits
