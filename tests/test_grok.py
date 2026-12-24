import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from limitdrasil.providers import Limit, ProviderError, grok

VERSION = "grok 2.0.25 (d45bc0d81417, public 1.0.116) [unified]\n"      # printed by the real CLI


class Grok(unittest.TestCase):
    def fetch(self, version, usage=None):
        """Run fetch() with canned CLI answers; also return the arguments it was called with."""
        calls = []

        def run(command, timeout):
            calls.append(command[1:])
            return (0, version) if command[1:] == ["--version"] else usage

        with patch.object(grok, "run", run), patch.object(grok.Grok, "command", lambda self: "grok"):
            try:
                return grok.Grok().fetch(), calls
            except ProviderError as error:
                return error, calls

    def test_limits(self):
        # Not seen live: this shape needs a signed-in account.
        usage = '{"status": "ok", "period": "weekly", "usedPercent": 12.5, "resetsAt": null, "partialFailure": null}'
        self.assertEqual(self.fetch(VERSION, (0, usage))[0], [Limit(12.5, 10080)])

    def test_no_limits(self):
        for answer in ((1, ""),                                          # signed out (seen live)
                       (0, '{\n  "status": "modelEndpoint"\n}\n'),       # own model server (seen live)
                       (0, "Usage limits are managed by your team.\n")):
            error, _ = self.fetch(VERSION, answer)
            self.assertEqual((error.code, error.retry), ("no_limits", True))

    def test_other_versions_never_get_the_usage_command(self):
        for version in ("grok 1.0.116 (abc)\n", "2026.01.01-abc\n", ""):
            error, calls = self.fetch(version)
            self.assertEqual((error.code, error.retry), ("unsupported", False))
            self.assertEqual(calls, [["--version"]])

    def test_finds_the_default_install(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(grok.shutil, "which", lambda name: None):
            home = Path(temp)
            with patch.object(grok.Path, "home", lambda: home), patch.dict(os.environ):
                os.environ.pop("GROK_HOME", None)
                self.assertFalse(grok.Grok().available())
                for folder, name in ((".grok", "grok"), (".grok", "grok.exe"), ("moved", "grok")):
                    path = home / folder / "bin" / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.touch()
                    if folder == "moved":
                        os.environ["GROK_HOME"] = str(home / folder)
                    self.assertEqual(grok.Grok().command(), str(path))


if __name__ == "__main__":
    unittest.main()
