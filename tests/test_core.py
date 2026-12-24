import io
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from limitdrasil import config
from limitdrasil.i18n import TEXT, reset_text, window_name
from limitdrasil.providers import Limit, load_providers
from limitdrasil.providers import antigravity, copilot, grok
from limitdrasil.providers.claude import parse_reset, parse_usage
from limitdrasil.providers.codex import parse_rate_limits
from limitdrasil.render import render
from limitdrasil.themes import load_themes

NOW = datetime(2026, 12, 24, 13, 0)


class Claude(unittest.TestCase):
    def test_usage(self):
        text = ("You are using your subscription\n\n"
                "Current session: 38% used · resets Dec 24, 2:40pm (Europe/Istanbul)\n"
                "Current week (all models): 41% used · resets Dec 29, 6pm (Europe/Istanbul)\n"
                "Current week (Opus): 7% used\n  84%  Start fresh when you switch tasks")
        self.assertEqual(parse_usage(text, NOW), [
            Limit(38, 300, datetime(2026, 12, 24, 14, 40).timestamp()),
            Limit(41, 10080, datetime(2026, 12, 29, 18).timestamp()),
            Limit(7, 10080, None, "Opus")])

    def test_reset(self):
        self.assertEqual(parse_reset("Jan 2, 12am (UTC)", NOW), datetime(2027, 1, 2).timestamp())
        self.assertEqual(parse_reset("1am", NOW), datetime(2026, 12, 25, 1).timestamp())
        self.assertIsNone(parse_reset("soon", NOW))


class Codex(unittest.TestCase):
    def test_limits(self):
        week = {"usedPercent": 9, "windowDurationMins": 10080, "resetsAt": 5}
        self.assertEqual(parse_rate_limits({"rateLimits": {"primary": week, "secondary": None}}), [Limit(9, 10080, 5)])
        self.assertEqual(parse_rate_limits({"rateLimitsByLimitId": {"x": {"limitName": "Mini", "primary": week}}}),
                         [Limit(9, 10080, 5, "Mini")])
        self.assertEqual(parse_rate_limits({}), [])


class Copilot(unittest.TestCase):
    def test_quota(self):
        now = datetime(2026, 12, 24, tzinfo=timezone.utc)
        new_year = datetime(2027, 1, 1, tzinfo=timezone.utc).timestamp()
        old = {"quotaSnapshots": {"premium_interactions": {"remainingPercentage": 75, "resetDate": "2026-12-24"},
                                  "chat": {"isUnlimitedEntitlement": True, "remainingPercentage": 100}}}
        self.assertEqual(copilot.parse_quota(old, now), [Limit(25, 43200, new_year)])
        new = {"meters": [{"percentRemaining": 40, "windowDuration": "PT5H", "resetsAt": "2027-01-01T00:00:00Z"},
                          {"percentRemaining": None, "windowDuration": "P1W"}]}
        self.assertEqual(copilot.parse_quota(new, now), [Limit(60, 300, new_year)])
        self.assertEqual(copilot.parse_quota({}, now), [])

    def test_framing(self):
        stream = io.BytesIO()
        copilot.write_message(stream, {"id": 1, "x": "ş"})
        stream.seek(0)
        self.assertEqual(copilot.read_message(stream), {"id": 1, "x": "ş"})


class Antigravity(unittest.TestCase):
    def test_usage(self):
        buckets = [{"window": "weekly", "remaining_fraction": 0.92, "reset_time": "2027-01-01T00:00:00Z"},
                   {"window": "5h"}]
        data = {"command": {"data": {"groups": [{"name": "Gemini Models", "buckets": buckets}]}}}
        self.assertEqual(antigravity.parse_usage(data), [
            Limit(8, 10080, datetime(2027, 1, 1, tzinfo=timezone.utc).timestamp(), "Gemini Models")])


class Grok(unittest.TestCase):
    def test_usage(self):
        data = {"status": "ok", "period": "monthly", "usedPercent": 1.8, "resetsAt": "2027-01-01T00:00:00Z"}
        new_year = datetime(2027, 1, 1, tzinfo=timezone.utc).timestamp()
        self.assertEqual(grok.parse_usage(data), [Limit(1.8, 43200, new_year)])
        self.assertEqual(grok.parse_usage({"status": "managedByTeam"}), [])
        self.assertEqual(grok.parse_usage({**data, "partialFailure": "x"}), [])


class Text(unittest.TestCase):
    def test_languages_have_the_same_keys(self):
        for block in TEXT.values():
            self.assertEqual(block.keys(), TEXT["en"].keys())

    def test_names(self):
        self.assertEqual(window_name(TEXT["en"], Limit(0, 300)), "5-hour")
        self.assertEqual(window_name(TEXT["tr"], Limit(0, 43200)), "Aylık")
        self.assertEqual(reset_text(TEXT["en"], Limit(0, 300, 8040), 0), "resets in 2h 14m")
        self.assertEqual(reset_text(TEXT["tr"], Limit(0, 300, 5), 9), "yenileniyor…")


class Files(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)

    def test_config(self):
        self.assertEqual(config.load(self.dir), config.DEFAULTS)
        saved = {**config.DEFAULTS, "scale": 1.5, "hidden": ["codex"]}
        config.save(self.dir, saved)
        self.assertEqual(config.load(self.dir), saved)
        for broken in ("{", "[]", json.dumps({"position": ["a", 1], "scale": "big"})):
            (self.dir / "config.json").write_text(broken)
            loaded = config.load(self.dir)
            self.assertEqual((loaded["position"], loaded["scale"]), ([40, 40], 1.0))

    def test_plugins(self):
        (self.dir / "good.py").write_text(
            "from limitdrasil.providers import Limit, Provider\n"
            "class Mine(Provider):\n    id = name = 'mine'\nPROVIDER = Mine()\n")
        self.assertEqual([p.id for p in load_providers(self.dir)], ["claude", "codex", "copilot", "antigravity", "grok",
                                                                     "jetbrains", "amp", "kiro", "muse", "mine"])

    def test_every_theme_draws(self):
        (self.dir / "broken.json").write_text('{"name": "x"}')
        themes = load_themes(self.dir)
        self.assertEqual(set(themes), {"midnight", "paper", "orbit", "terminal", "worldtree", "alloy", "thunder",
                                       "frostember", "desertlab", "counsel", "neoncity",
                                       "silverhunt", "palmcoast", "matchday"})
        tools = [("A", [Limit(0), Limit(100, 300, 99, "x" * 80)], "failed", False), ("B", None, "no_limits", True)]
        for theme in themes.values():
            render(theme, TEXT["en"], tools, 1, 0)


if __name__ == "__main__":
    unittest.main()
