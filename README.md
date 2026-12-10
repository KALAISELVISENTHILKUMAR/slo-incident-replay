# SLO Incident Replay

[Open the browser tool](https://kalaiselvisenthilkumar.github.io/slo-incident-replay/). Choose or paste authorized aggregate CSV to view rolling budgets and alert transitions. Runs on demand in the browser; no production telemetry is collected.

Checks streamed SLO counters on GitHub Actions and detects unresolved alert states.

## Browser workbench

The static workbench in `docs/` accepts a selected or pasted CSV and runs the stock rules as soon as you analyze the input. It shows unresolved alerts, rolling budget and a transition timeline, and exports JSON locally. It does not upload input or fetch metrics. Only authorized aggregate counts belong in the workbench. Optional custom rule files are a CLI feature.

Preview from the repository root with `python3 -m http.server 8000 --bind 127.0.0.1 --directory docs`, then visit `http://127.0.0.1:8000/`. Run browser engine checks with `node --test tests/browser-engine.test.cjs`.

## Run online

Open the [verified GitHub Actions run](https://github.com/KALAISELVISENTHILKUMAR/slo-incident-replay/actions/runs/48583263788) for the decision summary and 9 passing tests. This workflow runs on pushes to `main` or when started manually. It evaluates `ci-input/aggregates.csv`. Provide the CSV format documented below, with only authorized non-sensitive aggregate counts. This evaluates committed readings; it does not connect to a live metrics provider.

This is event-driven CI, not an always-on service.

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

## Live local input

Use a previously authorized aggregate exporter or any standard local pipe. It must emit a single CSV header followed by completed rows, and flush each line. Supply only counts, never customer or request-level data.

```sh
printf 'minute,requests,errors\n0,200,100\n1,200,0\n2,200,0\n3,200,0\n' |
  python3 slo_replay.py - --stream

python3 slo_replay.py recovered.csv --stream
```

Use the first line exactly as shown. The minute field is a nonnegative strictly increasing event-time index; an exporter may use integer UTC epoch minutes consistently. Requests and errors are nonnegative integer counts with errors no greater than requests. Supply one row per observed minute. Missing rows remain unknown and create no wall-clock triggers. An exporter can keep stdin open and flush each new row; a regular input file ends at EOF, rather than tailing future appends.

The streaming CLI emits one JSON report per row, flushed immediately. The initial high-error demo row fires both rules; subsequent rows update rolling budgets and put transitions into each row's events array. Active rules are in active; reports do not repeat old transitions. The streaming engine retains only rolling window counts and active rules, not raw request details or historical transitions. With --fail-if-active the exit code is 1 if a rule remains active at EOF; invalid input stops with code 2 after any already-emitted reports. The monitor does not poll or contact live services or emit external alerts.

To follow an existing authorized append-only file on Linux without changing its producer, use `tail -n +1 -f authorized-aggregates.csv | python3 slo_replay.py - --stream`. Start with one header; append complete sorted rows. Do not rotate or truncate the file midstream. An exporter pipe is preferable when the file rotates.
