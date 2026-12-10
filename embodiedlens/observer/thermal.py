"""A3 — thermal watchdog (spec 2026-08-28 decision 7).

Right-sized (PLAN.md): the Orin throttles in HARDWARE — this is early
warning for unattended runs, not damage-prevention theater. Evidence for
the initial thresholds: hottest measured run to date 53.9 °C (row #6
era); 70/80 °C sit far under silicon limits and far over our observed
ceiling; re-pinned from Day 13b / Week-4 VLM measured curves.

The hard-level kill is allowlist-only and the allowlist REJECTS the
daemon and arbiter at construction (adversarial 9): no configuration
mistake can point the gun at the safety plane. Default allowlist is
empty — armed no earlier than Week 4, when a model process exists.
"""

SOFT_C = 70.0
HARD_C = 80.0
HYSTERESIS_C = 3.0
_NEVER_KILL = ("reachy-mini-daemon", "arbiter", "daemon")


class ThermalWatchdog:
    def __init__(self, kill=None, allowlist: list[str] | None = None,
                 soft_c: float = SOFT_C, hard_c: float = HARD_C):
        allowlist = list(allowlist or [])
        for name in allowlist:
            if any(bad in name for bad in _NEVER_KILL):
                raise ValueError(
                    f"{name!r} can never be thermal-kill targeted "
                    "(spec adversarial 9: the safety plane is excluded "
                    "structurally, not by configuration discipline)")
        self._kill = kill or (lambda name: None)
        self._allow = allowlist
        self._soft = soft_c
        self._hard = hard_c
        self._soft_armed = True
        self._hard_armed = True
        self.stale = False
        self.last_temp_c: float | None = None

    def sample(self, temp_c: float | None) -> dict | None:
        """Feed one temperature sample; returns an alert dict or None."""
        if temp_c is None:
            self.stale = True           # tile shows STALE-with-age; never
            return None                 # alert off a missing sample
        self.stale = False
        self.last_temp_c = temp_c
        # re-arm on a real drop below (threshold - hysteresis)
        if temp_c < self._soft - HYSTERESIS_C:
            self._soft_armed = True
        if temp_c < self._hard - HYSTERESIS_C:
            self._hard_armed = True
        if temp_c >= self._hard and self._hard_armed:
            self._hard_armed = False
            if self._allow:
                for name in self._allow:
                    self._kill(name)
                action = "killed " + " ".join(self._allow)
            else:
                action = "alert_only"
            return {"level": "hard", "temp_c": temp_c,
                    "threshold": self._hard, "action": action}
        if temp_c >= self._soft and self._soft_armed:
            self._soft_armed = False
            return {"level": "soft", "temp_c": temp_c,
                    "threshold": self._soft, "action": "alert_only"}
        return None
