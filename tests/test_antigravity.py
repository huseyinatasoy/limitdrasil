import json
import unittest
from datetime import datetime, timezone
from unittest import mock

from limitdrasil.providers import Limit, ProviderError, antigravity

# Printed by agy 1.6.4 on Windows; the conversation id and the readable "response" text are removed.
REAL = json.dumps({
    "conversation_id": "", "status": "SUCCESS", "response": "",
    "command": {"name": "usage", "data": {"groups": [
        {"name": "Gemini Models", "buckets": [
            {"id": "gemini-weekly", "name": "Weekly Limit Remaining", "window": "weekly",
             "remaining_fraction": 1, "reset_time": "2026-12-31T11:59:17Z"},
            {"id": "gemini-5h", "name": "Five Hour Limit Remaining", "window": "5h",
             "remaining_fraction": 1, "reset_time": "2026-12-24T16:59:17Z"}]},
        {"name": "Claude and GPT models", "buckets": [
            {"id": "3p-weekly", "name": "Weekly Limit Remaining", "window": "weekly", "remaining_fraction": 1},
            {"id": "3p-5h", "name": "Five Hour Limit Remaining", "window": "5h", "remaining_fraction": 1}]}]}}})


class Fetch(unittest.TestCase):
    def fetch(self, *results):
        with mock.patch.object(antigravity.Antigravity, "command", return_value="agy"), \
                mock.patch.object(antigravity, "run", side_effect=results) as self.run_tool:
            return antigravity.Antigravity().fetch()

    def test_real_output(self):
        week = datetime(2026, 12, 31, 11, 59, 17, tzinfo=timezone.utc).timestamp()
        hours = datetime(2026, 12, 24, 16, 59, 17, tzinfo=timezone.utc).timestamp()
        self.assertEqual(self.fetch((0, "Signed in"), (0, REAL)), [
            Limit(0, 10080, week, "Gemini Models"), Limit(0, 300, hours, "Gemini Models"),
            Limit(0, 10080, None, "Claude and GPT models"), Limit(0, 300, None, "Claude and GPT models")])

    def test_signed_out_never_asks_for_usage(self):
        with self.assertRaises(ProviderError) as error:
            self.fetch((1, ""))
        self.assertEqual(error.exception.code, "no_limits")
        self.assertEqual(self.run_tool.call_count, 1)


if __name__ == "__main__":
    unittest.main()
