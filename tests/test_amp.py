import unittest
from unittest.mock import patch

from limitdrasil.providers import Limit, ProviderError, amp

# Text shapes reported by a third party (CodexBar); not yet seen with a real account.
TIER = ("Signed in as user@example.com\n"
        "Amp Megawatt Tier: agent usage $15 of $20 remaining (75%), orb usage 1,125h of 1,500h a1.small orb hours "
        "remaining (75%) - period 2026-12-13 to 2027-01-13, resets upon renewal in 20 days\n"
        "Individual credits: $20 remaining - https://ampcode.com/settings\n")
VERSION = "0.0.1798099239-g83542b (released 2026-12-24T08:00:39.000Z, 3h ago)\n"


class Parsing(unittest.TestCase):
    def test_tier(self):
        expected = [Limit(25, 43200, None, "Agent"), Limit(25, 43200, None, "Orb")]
        self.assertEqual(amp.parse_usage(TIER), expected)
        self.assertEqual(amp.parse_usage(TIER.replace("Amp Megawatt Tier:", "**Amp Megawatt Tier:**")), expected)

    def test_percentages(self):
        text = ("Amp Free: 61% remaining today (resets daily) - https://ampcode.com/settings\n"
                "Amp Megawatt Subscription: 68% other usage and 97% orb usage remaining - resets upon renewal in 5 days")
        self.assertEqual(amp.parse_usage(text), [
            Limit(39, 1440, None, "Free"), Limit(32, 43200, None, "Agent"), Limit(3, 43200, None, "Orb")])

    def test_no_allowance(self):
        for text in ("", "Individual credits: $12.50 remaining", "Workspace Team: $7.25 remaining",
                     "Workspace Team: usage paid by your enterprise",
                     "Amp Megawatt Tier: agent usage $0 of $0 remaining"):
            self.assertEqual(amp.parse_usage(text), [], text)


class Fetch(unittest.TestCase):
    def fetch(self, *replies):
        provider = amp.Amp()
        with patch.object(provider, "command", return_value="amp"), patch.object(amp, "run", side_effect=replies) as run:
            try:
                return provider.fetch(), run.call_count
            except ProviderError as error:
                return (error.code, error.retry), run.call_count

    def test_reads_limits(self):
        limits, calls = self.fetch((0, VERSION), (0, TIER))
        self.assertEqual((len(limits), calls), (2, 2))

    def test_never_asks_an_old_or_other_program(self):
        for version in ("0.0.1769472122-gc136b9 (released 2026-01-27)", "amp 0.7.1", ""):
            self.assertEqual(self.fetch((0, version)), (("unsupported", False), 1))

    def test_signed_out(self):
        self.assertEqual(self.fetch((0, VERSION), (1, "")), (("no_limits", True), 2))


if __name__ == "__main__":
    unittest.main()
