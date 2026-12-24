import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from limitdrasil.providers import Limit, ProviderError, muse

VERSION = "Muse Code 1.5.5 (1.5.5-R11585.1)\n"
DATA = {"schemaVersion": 1, "reason": None, "hint": None, "allowance": {
    "tier": "Muse Code High Usage", "asOfMs": 1794410646932, "source": "mint",
    "window": {"usedPercent": 1, "resetsAtMs": 1794425298000},
    "weekly": {"usedPercent": 32, "resetsAtMs": 1794787200000}}}
NO_DATA = {"allowance": None, "reason": "server_sent_no_usage", "schemaVersion": 1}


class Parse(unittest.TestCase):
    def test_both_windows(self):
        self.assertEqual(muse.parse_usage(DATA), [Limit(1, 300, 1794425298), Limit(32, 10080, 1794787200)])

    def test_missing_values_are_not_invented(self):
        self.assertEqual(muse.parse_usage(NO_DATA), [])
        self.assertEqual(muse.parse_usage({"schemaVersion": 1, "allowance": {"weekly": {"usedPercent": 0}}}),
                         [Limit(0, 10080, None)])

    def test_reported_window_length_wins(self):
        window = {"usedPercent": 103, "resetsAtMs": 1794425298000, "windowDurationMins": 120}
        self.assertEqual(muse.parse_usage({"schemaVersion": 1, "allowance": {"window": window}}),
                         [Limit(103, 120, 1794425298)])


class Fetch(unittest.TestCase):
    def fetch(self, *answers):
        with mock.patch.object(muse.Muse, "command", return_value="muse"), \
                mock.patch.object(muse, "run", side_effect=answers) as self.run_tool:
            return muse.Muse().fetch()

    def code(self, *answers):
        with self.assertRaises(ProviderError) as caught:
            self.fetch(*answers)
        return caught.exception.code

    def test_reads_limits(self):
        self.assertEqual(len(self.fetch((0, VERSION), (0, json.dumps(DATA)))), 2)
        self.assertEqual(self.run_tool.call_args.args[0], ["muse", "usage", "--json"])

    def test_old_or_unknown_version_is_never_asked(self):
        for version in ("Muse Code 1.4.12 (1.4.12-R1)", "muse 2.0.0", ""):
            self.assertEqual(self.code((0, version)), "unsupported")
            self.assertEqual(self.run_tool.call_count, 1)
        self.assertTrue(self.fetch((0, "Muse Code 1.4.13 (1.4.13-R1)"), (0, json.dumps(DATA))))

    def test_no_numbers(self):
        self.assertEqual(self.code((0, VERSION), (1, "")), "no_limits")       # signed out
        self.assertEqual(self.code((0, VERSION), (0, json.dumps(NO_DATA))), "no_limits")
        self.assertEqual(self.code((0, VERSION), (0, '{"schemaVersion": 2}')), "unsupported")
        for broken in ("", "text", "[]", "{}"):
            self.assertEqual(self.code((0, VERSION), (0, broken)), "failed")


class Install(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name).resolve()

    def test_launcher_is_replaced_by_its_program(self):
        for launcher, program in (("muse.cmd", "muse-bin-1.5.5-R1.1.exe"), ("muse", "muse-bin-1.5.5-R1.1")):
            with self.subTest(launcher):
                (self.dir / launcher).write_text("#!/usr/bin/env bash\n")
                (self.dir / ".muse-version").write_text("1.5.5-R1.1\n")
                self.assertIsNone(muse.installed_binary(self.dir / launcher))     # program missing
                (self.dir / program).write_bytes(b"x")
                self.assertEqual(muse.installed_binary(self.dir / launcher), str(self.dir / program))
                (self.dir / program).unlink()

    def test_plain_program(self):
        (self.dir / "muse").write_bytes(b"\x7fELF")
        self.assertEqual(muse.installed_binary(self.dir / "muse"), str(self.dir / "muse"))
        self.assertIsNone(muse.installed_binary(self.dir / "missing"))


if __name__ == "__main__":
    unittest.main()
