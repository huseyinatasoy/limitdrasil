"""Made-up numbers for --demo and screenshots."""
import time

from .base import Limit, Provider


class Demo(Provider):
    def __init__(self, id, name, limits):
        self.id, self.name = id, name
        now = time.time()
        self.limits = [Limit(used, minutes, now + left * 60 + 30) for used, minutes, left in limits]

    def available(self):
        return True

    def fetch(self):
        return self.limits


def demo_providers():
    return [Demo("claude", "Claude", [(38, 300, 134), (81, 10080, 7560)]),
            Demo("codex", "Codex", [(12, 300, 221), (94, 10080, 1505)])]
