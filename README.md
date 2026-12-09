# SLO Incident Replay

An AI-assisted portfolio reference that simulates request-based service-level objective alerts on deterministic, synthetic traffic. Use it to ask whether a deployment-shaped spike would page, when the signal recovers, and how much of the rolling error budget it consumes.

## Setup and demo

Use Python 3.10 or later. No dependencies or infrastructure are required.

```sh
python3 slo_replay.py recovered.csv --rules rules.json
python3 generate.py --scenario active > active.csv
python3 slo_replay.py active.csv --fail-if-active
python3 -m unittest -v
```

The first replay produces firing and resolved events and finishes with no active rules. Its final budget has 550 errors against 120 allowed at the 99% SLO. The second replay stops mid-incident and exits 1. Invalid input exits 2.

## Mechanics

Each CSV row contains one event-time minute label and counts of total requests and failed requests. Counts are aggregated before division, avoiding averaging low- and high-traffic minutes equally. For a rule, both its short and long rolling burn rates must reach the threshold. Each rate divides observed error fraction by the permitted error fraction (one minus the target). The windows include minutes strictly greater than current-minute minus window-size. A minimum sample floor suppresses transitions where evidence is insufficient. Gaps are missing observations, not synthetic successes; the simulator evaluates only on observed rows. No traffic yields an unknown budget consumption fraction.

Individual alert transitions, active rules, and the final rolling budget are returned as JSON. Rule thresholds are fixtures for exploration, not production defaults. Production integrations, live telemetry, and alert delivery are out of scope. This does not predict incidents or infer their cause.
