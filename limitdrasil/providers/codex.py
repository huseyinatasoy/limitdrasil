"""Codex: asks the user's own Codex through `codex app-server` (JSON-RPC over stdio)."""
import json
import shutil
import subprocess
import threading

from .. import __version__
from .base import Limit, Provider, ProviderError, kill_tree, start, vscode_extension_files


def parse_rate_limits(result):
    groups = result.get("rateLimitsByLimitId") or {"codex": result.get("rateLimits") or {}}
    limits = []
    for key, group in groups.items():
        detail = None if key == "codex" else (group.get("limitName") or key)
        for window in (group.get("primary"), group.get("secondary")):
            if window:
                limits.append(Limit(float(window["usedPercent"]), window.get("windowDurationMins"),
                                    window.get("resetsAt"), detail))
    return limits


class Codex(Provider):
    id = "codex"
    name = "Codex"
    url = "https://developers.openai.com/codex/cli"
    interval = 120

    def command(self):
        found = shutil.which("codex")
        if found:
            return found
        bundled = (vscode_extension_files("openai.chatgpt-*/bin/*/codex.exe")
                   or vscode_extension_files("openai.chatgpt-*/bin/*/codex"))
        return bundled[0] if bundled else None

    def available(self):
        return self.command() is not None

    def fetch(self):
        proc = start([self.command(), "app-server"], stdin=subprocess.PIPE, encoding="utf-8")
        timer = threading.Timer(45, kill_tree, [proc])
        timer.start()

        def send(message):
            proc.stdin.write(json.dumps(message) + "\n")
            proc.stdin.flush()

        try:
            send({"id": 1, "method": "initialize", "params": {
                "clientInfo": {"name": "limitdrasil", "title": "Limitdrasil", "version": __version__}}})
            for line in proc.stdout:
                message = json.loads(line)
                if message.get("id") not in (1, 2) or "method" in message:
                    continue
                if "error" in message:
                    raise ProviderError("failed" if message["id"] == 1 else "no_limits")
                if message["id"] == 1:
                    send({"method": "initialized"})
                    send({"id": 2, "method": "account/rateLimits/read"})
                    continue
                limits = parse_rate_limits(message["result"])
                if not limits:
                    raise ProviderError("no_limits")
                return limits
            raise ProviderError("failed")
        except (OSError, ValueError, KeyError):
            raise ProviderError("failed")
        finally:
            timer.cancel()
            kill_tree(proc)
            proc.wait()
            proc.stdout.close()
            try:
                proc.stdin.close()
            except OSError:
                pass
