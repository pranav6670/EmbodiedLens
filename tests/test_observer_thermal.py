"""A3 (spec 2026-08-28 observability): thermal watchdog — soft alert
with hysteresis, hard-level allowlist-only kill (adversarial 9: daemon
and arbiter are structurally untargetable), stale-sample handling
(adversarial 10)."""

import unittest

from embodiedlens.observer.thermal import (HARD_C, HYSTERESIS_C, SOFT_C,
                                           ThermalWatchdog)


class FakeKiller:
    def __init__(self):
        self.killed = []

    def __call__(self, name):
        self.killed.append(name)


class TestThermalWatchdog(unittest.TestCase):
    def setUp(self):
        self.kill = FakeKiller()
        self.w = ThermalWatchdog(kill=self.kill)

    def test_below_soft_is_quiet(self):
        self.assertIsNone(self.w.sample(SOFT_C - 1))

    def test_soft_crossing_alerts_once_with_hysteresis(self):
        a = self.w.sample(SOFT_C + 1)
        self.assertEqual((a["level"], a["temp_c"]), ("soft", SOFT_C + 1))
        self.assertIsNone(self.w.sample(SOFT_C + 2))     # no re-alert
        self.assertIsNone(self.w.sample(SOFT_C - 1))     # inside hysteresis
        self.assertIsNone(self.w.sample(SOFT_C - HYSTERESIS_C - 0.1))
        self.assertIsNotNone(self.w.sample(SOFT_C + 1))  # re-armed

    def test_hard_with_empty_allowlist_kills_nothing(self):
        # adversarial 9: default allowlist is EMPTY — alert only
        a = self.w.sample(HARD_C + 1)
        self.assertEqual(a["level"], "hard")
        self.assertEqual(a["action"], "alert_only")
        self.assertEqual(self.kill.killed, [])

    def test_hard_kills_only_allowlisted(self):
        w = ThermalWatchdog(kill=self.kill, allowlist=["vlm-server"])
        a = w.sample(HARD_C + 1)
        self.assertEqual(a["action"], "killed vlm-server")
        self.assertEqual(self.kill.killed, ["vlm-server"])

    def test_daemon_and_arbiter_never_allowlistable(self):
        # structural exclusion, not configuration discipline
        with self.assertRaises(ValueError):
            ThermalWatchdog(kill=self.kill,
                            allowlist=["reachy-mini-daemon"])
        with self.assertRaises(ValueError):
            ThermalWatchdog(kill=self.kill, allowlist=["arbiter"])

    def test_stale_sample_reports_stale_not_last_good(self):
        # adversarial 10: the health tile shows STALE-with-age, and the
        # watchdog never alerts off a None
        self.assertIsNone(self.w.sample(None))
        self.assertTrue(self.w.stale)
        self.w.sample(50.0)
        self.assertFalse(self.w.stale)


if __name__ == "__main__":
    unittest.main()
