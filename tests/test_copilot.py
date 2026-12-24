"""Messages recorded from Copilot CLI 1.0.129, without account data."""
import io
import subprocess
import unittest
from unittest import mock

from limitdrasil.providers import ProviderError, copilot

CONNECTED = {"jsonrpc": "2.0", "id": 1, "result": {"ok": True, "protocolVersion": 4, "version": "1.0.129"}}
AUTH_CHANGED = {"jsonrpc": "2.0", "method": "account.authChanged", "params": {"authInfo": {"type": "gh-cli"}}}
SIGNED_OUT = "Request account.getQuota failed with message: Not authenticated. Please authenticate first."
NO_TOKEN = ("Request account.getQuota failed with message: GitHub credential authority error: "
            "GitHub CLI could not provide a token for the selected account")


def failure(number, text):
    return {"jsonrpc": "2.0", "id": number, "error": {"code": -32603, "message": text}}


class Process:
    """Stands in for the CLI: answers from a recording, exits when stdin closes."""

    def __init__(self, messages, hangs=False):
        self.stdin, self.stdout, self.hangs = io.BytesIO(), io.BytesIO(), hangs
        for message in messages:
            copilot.write_message(self.stdout, message)
        self.stdout.seek(0)

    def wait(self, timeout=None):
        if self.hangs and timeout:
            raise subprocess.TimeoutExpired("copilot", timeout)
        return 0


class CopilotCli(unittest.TestCase):
    def fetch_error(self, *messages, **options):
        proc = Process(messages, **options)
        with mock.patch.object(copilot, "start", return_value=proc), \
                mock.patch.object(copilot, "kill_tree") as self.kill, \
                mock.patch.object(copilot.Copilot, "command", return_value="copilot"), \
                self.assertRaises(ProviderError) as caught:
            copilot.Copilot().fetch()
        self.assertTrue(proc.stdin.closed and proc.stdout.closed)
        self.kill.assert_called_once_with(proc)
        return caught.exception.code

    def test_sign_in_problems(self):
        for text in (SIGNED_OUT, NO_TOKEN):
            self.assertEqual(self.fetch_error(CONNECTED, AUTH_CHANGED, failure(2, text)), "no_limits")

    def test_other_failures(self):      # not recorded
        self.assertEqual(self.fetch_error(CONNECTED, failure(2, "fetch failed")), "failed")
        self.assertEqual(self.fetch_error(failure(1, "x")), "unsupported")
        self.assertEqual(self.fetch_error(CONNECTED), "failed")
        self.assertEqual(self.fetch_error(CONNECTED, hangs=True), "failed")


if __name__ == "__main__":
    unittest.main()
