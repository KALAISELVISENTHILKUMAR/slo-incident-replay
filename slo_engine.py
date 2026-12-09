"""Deterministic event-time replay of synthetic service reliability data."""
from collections import deque
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Observation:
    minute: int
    requests: int
    errors: int

    def __post_init__(self):
        if not 0 <= self.errors <= self.requests or self.minute < 0:
            raise ValueError("require minute >= 0 and 0 <= errors <= requests")


@dataclass(frozen=True)
class Rule:
    name: str
    short: int
    long: int
    burn: float
    min_requests: int

    def __post_init__(self):
        if not self.name or not 0 < self.short < self.long or not isfinite(self.burn) or self.burn <= 0 or self.min_requests <= 0:
            raise ValueError("rule needs a name, 0 < short < long, positive burn and min_requests")


class RollingWindow:
    def __init__(self, minutes):
        if minutes <= 0:
            raise ValueError("window minutes must be positive")
        self.minutes = minutes
        self.queue = deque()
        self.requests = self.errors = 0

    def track(self, point):
        while self.queue and self.queue[0].minute <= point.minute - self.minutes:
            expired = self.queue.popleft()
            self.requests -= expired.requests
            self.errors -= expired.errors
        self.queue.append(point)
        self.requests += point.requests
        self.errors += point.errors

    def burn(self, allowed_rate):
        return self.errors / self.requests / allowed_rate if self.requests else None


def simulate(observations, target, budget_minutes, rules):
    if not 0 < target < 1:
        raise ValueError("target must be greater than 0 and less than 1")
    rules = tuple(rules)
    names = {r.name for r in rules}
    if not rules or len(names) != len(rules):
        raise ValueError("at least one rule with a unique name is required")
    windows = {w: RollingWindow(w) for w in {budget_minutes, *(r.short for r in rules), *(r.long for r in rules)}}
    allowed_rate = 1 - target
    active = {}
    events = []
    previous = -1
    for point in observations:
        if point.minute <= previous:
            raise ValueError("observation minutes must be strictly increasing")
        previous = point.minute
        for window in windows.values():
            window.track(point)
        for rule in rules:
            short, long = windows[rule.short], windows[rule.long]
            if min(short.requests, long.requests) < rule.min_requests:
                continue  # unknown evidence is neither a firing signal nor a recovery
            short_burn, long_burn = short.burn(allowed_rate), long.burn(allowed_rate)
            firing = short_burn >= rule.burn - 1e-12 and long_burn >= rule.burn - 1e-12
            if firing != (rule.name in active):
                if firing:
                    active[rule.name] = point.minute
                else:
                    active.pop(rule.name)
                events.append({"minute": point.minute, "rule": rule.name, "state": "firing" if firing else "resolved",
                               "short_burn": round(short_burn, 8), "long_burn": round(long_burn, 8)})
    if previous == -1:
        raise ValueError("at least one observation is required")
    budget = windows[budget_minutes]
    allowed = budget.requests * allowed_rate
    return {"last_minute": previous, "target": target, "budget_minutes": budget_minutes,
            "budget": {"requests": budget.requests, "errors": budget.errors, "allowed_errors": round(allowed, 8),
                       "remaining_errors": round(allowed-budget.errors, 8),
                       "consumed_fraction": round(budget.errors/allowed, 8) if allowed else None},
            "events": events, "active": active}
