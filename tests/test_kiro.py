import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from limitdrasil.providers import kiro
from limitdrasil.providers.base import Limit, ProviderError

NEW_YEAR = datetime(2027, 1, 1, tzinfo=timezone.utc).timestamp()
# Shape reported by users of kiro-cli 3.x; the numbers are examples.
REPORT = ("Estimated Usage | resets on 2027-01-01 | KIRO PRO+\n"
          "Bonus credits\nTrial credits: 0.00/500 credits used, expires in 364 days\n"
          "Credits (500.00 of 2000 covered in plan), 25.0%\n"
          "Overages: Disabled\n")


class Parse(unittest.TestCase):
    def test_report(self):
        self.assertEqual(kiro.parse_usage(REPORT), [Limit(25, 43200, NEW_YEAR)])

    def test_colours(self):
        text = "\x1b[?25l\x1b[1mEstimated Usage\x1b[0m | resets on 2027-01-01 | KIRO FREE\r\n" \
               "\x1b[38;5;141mCredits\x1b[0m (0.00 of 50 covered in plan), 0.0%\r\n"
        self.assertEqual(kiro.parse_usage(text), [Limit(0, 43200, NEW_YEAR)])

    def test_over_the_plan(self):
        self.assertEqual(kiro.parse_usage(REPORT.replace("500.00 of", "3000.00 of"))[0].used, 100)

    def test_other_meter_keeps_its_name(self):
        self.assertEqual(kiro.parse_usage(REPORT.replace("\nCredits (", "\nSpec requests ("))[0].detail,
                         "Spec requests")

    def test_no_percentage(self):
        head = "Estimated Usage | resets on 2027-01-01 | KIRO CREDIT POOLING\n"
        self.assertEqual(kiro.parse_usage(head + "Credits (0.22 used)\n"), [])
        self.assertEqual(kiro.parse_usage(head + "Credits (0.00 of 0 covered in plan), 0.0%\n"), [])

    def test_not_a_report(self):
        self.assertIsNone(kiro.parse_usage("I can't show usage or quota data."))

    def test_reset_is_never_guessed(self):
        self.assertEqual(kiro.parse_reset("2027-01-01"), NEW_YEAR)
        self.assertIsNone(kiro.parse_reset("2027-01-15"))
        self.assertIsNone(kiro.parse_reset("Unknown"))


class Fetch(unittest.TestCase):
    def fetch(self, *answers):
        """Run fetch() with these (exit code, output) answers; return result or error, and the calls."""
        with mock.patch.object(kiro.Kiro, "command", return_value="kiro-cli"), \
                mock.patch.object(kiro, "run", side_effect=answers) as run:
            try:
                result = kiro.Kiro().fetch()
            except ProviderError as e:
                result = (e.code, e.retry)
        return result, [call.args[0][1:] for call in run.call_args_list]

    def test_signed_in(self):
        result, calls = self.fetch((0, "kiro-cli 3.14.0\n"), (0, "Logged in with Builder ID\n"), (0, REPORT))
        self.assertEqual(result, [Limit(25, 43200, NEW_YEAR)])
        self.assertEqual(calls[-1], ["chat", "--v2", "--no-interactive", "/usage"])

    def test_signed_out_never_opens_a_chat(self):
        result, calls = self.fetch((0, "kiro-cli 3.14.0\n"), (1, "Not logged in\n"))
        self.assertEqual((result, calls), (("no_limits", True), [["--version"], ["whoami"]]))

    def test_other_versions_are_not_asked(self):
        for version in ("kiro-cli 2.37.0\n", "kiro-cli 4.0.0\n", ""):
            result, calls = self.fetch((0, version))
            self.assertEqual((result, calls), (("unsupported", False), [["--version"]]))

    def test_model_answer_stops_polling(self):
        self.assertEqual(self.fetch((0, "kiro-cli 3.14.0"), (0, ""), (0, "I can't run /usage."))[0],
                         ("unsupported", False))

    def test_failure_is_retried(self):
        self.assertEqual(self.fetch((0, "kiro-cli 3.14.0"), (0, ""), (1, ""))[0], ("failed", True))


class Command(unittest.TestCase):
    def test_install_folders(self):
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(kiro.shutil, "which", return_value=None), \
                mock.patch.object(kiro.Path, "home", return_value=Path(folder)), \
                mock.patch.dict(os.environ, {"LOCALAPPDATA": folder, "ProgramFiles": ""}):
            for path in (Path(folder) / "Kiro-Cli/kiro-cli.exe", Path(folder) / ".local/bin/kiro-cli"):
                path.parent.mkdir(parents=True)
                path.touch()
                self.assertEqual(kiro.Kiro().command(), str(path))
                path.unlink()


if __name__ == "__main__":
    unittest.main()
