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


class ReplayEngine:
    """Keep only active rules and observations still inside a rolling window."""

    def __init__(self, target, budget_minutes, rules):
        if not 0 < target < 1:
            raise ValueError("target must be greater than 0 and less than 1")
        self.rules = tuple(rules)
        if not self.rules or len({r.name for r in self.rules}) != len(self.rules):
            raise ValueError("at least one rule with a unique name is required")
        sizes = {budget_minutes, *(r.short for r in self.rules), *(r.long for r in self.rules)}
        self.windows = {size: RollingWindow(size) for size in sizes}
        self.target, self.budget_minutes = target, budget_minutes
        self.allowed_rate = 1 - target
        self.active, self.previous = {}, -1

    def observe(self, point):
        if point.minute <= self.previous:
            raise ValueError("observation minutes must be strictly increasing")
        self.previous = point.minute
        for window in self.windows.values():
            window.track(point)
        events = []
        for rule in self.rules:
            short, long = self.windows[rule.short], self.windows[rule.long]
            if min(short.requests, long.requests) < rule.min_requests:
                continue  # unknown evidence is neither a firing signal nor a recovery
            short_burn, long_burn = short.burn(self.allowed_rate), long.burn(self.allowed_rate)
            firing = short_burn >= rule.burn - 1e-12 and long_burn >= rule.burn - 1e-12
            if firing != (rule.name in self.active):
                if firing:
                    self.active[rule.name] = point.minute
                else:
                    self.active.pop(rule.name)
                events.append({"minute": point.minute, "rule": rule.name, "state": "firing" if firing else "resolved",
                               "short_burn": round(short_burn, 8), "long_burn": round(long_burn, 8)})
        return self.report(events)

    def report(self, events):
        if self.previous == -1:
            raise ValueError("at least one observation is required")
        budget = self.windows[self.budget_minutes]
        allowed = budget.requests * self.allowed_rate
        return {"last_minute": self.previous, "target": self.target, "budget_minutes": self.budget_minutes,
                "budget": {"requests": budget.requests, "errors": budget.errors, "allowed_errors": round(allowed, 8),
                           "remaining_errors": round(allowed-budget.errors, 8),
                           "consumed_fraction": round(budget.errors/allowed, 8) if allowed else None},
                "events": events, "active": dict(self.active)}


def simulate(observations, target, budget_minutes, rules):
    engine = ReplayEngine(target, budget_minutes, rules)
    events = []
    for point in observations:
        events.extend(engine.observe(point)["events"])
    return engine.report(events)
