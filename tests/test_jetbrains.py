import json
import unittest
from unittest import mock

from limitdrasil.providers import jetbrains
from limitdrasil.providers.base import Limit, ProviderError

NOW = 1_798_000_000
DAY = 86400
REFILL = {"refill_last": (NOW - 10 * DAY) * 1000, "refill_next": (NOW + 20 * DAY) * 1000}
VERSION = "air 3.3.0 (commit: 0000000, built: 2026-12-18T14:00:00Z)\n"


class Parse(unittest.TestCase):
    def parse(self, **data):
        return jetbrains.parse_limit(data, NOW)

    def test_monthly_credits_without_top_up(self):
        self.assertEqual(self.parse(tariff_quota={"current": "2", "maximum": "20.00", "available": "18.00"},
                                    top_up_quota={"available": "99.00"}, used_dollars="2", max_dollars="119", **REFILL),
                         [Limit(10.0, 43200, NOW + 20 * DAY)])

    def test_nothing_is_invented(self):
        self.assertEqual(self.parse(tariff_quota={"maximum": 10, "available": 10}), [Limit(0.0, None, None)])
        self.assertEqual(self.parse(tariff_quota={"maximum": 10, "available": 5}, refill_next=REFILL["refill_next"]),
                         [Limit(50.0, None, NOW + 20 * DAY)])

    def test_totals_only(self):
        self.assertEqual(self.parse(used_dollars=5, max_dollars="20"), [Limit(25.0)])
        self.assertEqual(self.parse(used_dollars=5, max_dollars=20, top_up_quota={"available": 1}), [])

    def test_no_numbers(self):
        for data in ({}, {"managed": True, "used_dollars": 1, "max_dollars": 2}, {"used_dollars": 5},
                     {"tariff_quota": {"maximum": 0, "available": 0}}):
            self.assertEqual(self.parse(**data), [])

    def test_old_answer_is_not_shown(self):
        self.assertEqual(self.parse(tariff_quota={"maximum": 10, "available": 5}, refill_next=(NOW - 1) * 1000), [])

    def test_range(self):
        self.assertEqual(self.parse(tariff_quota={"maximum": 10, "available": 12}), [Limit(0.0)])
        self.assertEqual(self.parse(used_dollars=21, max_dollars=20), [Limit(100.0)])
        for bad in ("nan", "inf", -1, "x"):
            with self.assertRaises(ValueError):
                self.parse(tariff_quota={"maximum": 10, "available": bad})


class Fetch(unittest.TestCase):
    def fetch(self, *answers):
        provider = jetbrains.JetBrains()
        with mock.patch.object(provider, "command", return_value="air"), \
                mock.patch.object(jetbrains, "run", side_effect=answers) as self.run_mock:
            return provider.fetch()

    def fails(self, code, *answers):
        with self.assertRaises(ProviderError) as caught:
            self.fetch(*answers)
        self.assertEqual(caught.exception.code, code)

    def test_commands(self):
        out = json.dumps({"tariff_quota": {"maximum": "20", "available": "15"}})
        self.assertEqual(self.fetch((0, VERSION), (0, out)), [Limit(25.0)])
        self.assertEqual([c.args[0] for c in self.run_mock.call_args_list],
                         [["air", "--version"], ["air", "limit", "--json"]])

    def test_other_tools_called_air(self):
        for version in ("air 0.7.1", "v1.61.7, built with Go go1.23", "", VERSION.replace("3.3.0", "2.9.0")):
            self.fails("unsupported", (0, version))
            self.assertEqual(self.run_mock.call_count, 1)

    def test_errors(self):
        self.fails("no_limits", (0, VERSION), (1, ""))
        self.fails("no_limits", (0, VERSION), (0, "{}"))
        for out in ("not json", "[]", '{"tariff_quota": {"maximum": 5}}', '{"tariff_quota": 5}'):
            self.fails("failed", (0, VERSION), (0, out))


if __name__ == "__main__":
    unittest.main()
