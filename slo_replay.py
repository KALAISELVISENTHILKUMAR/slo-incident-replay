"""Replay synthetic per-minute request events against configurable SLO rules."""
import argparse
import csv
import json
import sys

from slo_engine import Observation, ReplayEngine, Rule, simulate


def csv_observations(source):
    reader = csv.DictReader(source)
    if reader.fieldnames != ["minute", "requests", "errors"]:
        raise ValueError("CSV header must be minute,requests,errors")
    for row in reader:
        if None in row or any(v is None for v in row.values()):
            raise ValueError(f"wrong field count on CSV line {reader.line_num}")
        try:
            yield Observation(*(int(row[key]) for key in reader.fieldnames))
        except ValueError as exc:
            raise ValueError(f"CSV line {reader.line_num}: expected nonnegative integer counts and errors <= requests") from exc


def read_csv(path):
    if path == "-":
        yield from csv_observations(sys.stdin)
    else:
        with open(path, encoding="utf-8", newline="") as source:
            yield from csv_observations(source)


STOCK = (Rule("fast", 3, 10, 8, 100), Rule("slow", 10, 30, 3, 100))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("traffic_csv", help="CSV file, or - to read authorized aggregate rows from stdin")
    parser.add_argument("--target", type=float, default=0.99)
    parser.add_argument("--budget-minutes", type=int, default=60)
    parser.add_argument("--rules", help="JSON file: list of rule objects overriding built-in rules")
    parser.add_argument("--fail-if-active", action="store_true")
    parser.add_argument("--stream", action="store_true", help="flush one JSON report per valid observation")
    args = parser.parse_args(argv)
    try:
        rules = STOCK
        if args.rules:
            with open(args.rules, encoding="utf-8") as source:
                rules = [Rule(**mapping) for mapping in json.load(source)]
        points = read_csv(args.traffic_csv)
        if args.stream:
            engine = ReplayEngine(args.target, args.budget_minutes, rules)
            for point in points:
                result = engine.observe(point)
                print(json.dumps(result, sort_keys=True), flush=True)
            result = engine.report([])
        else:
            result = simulate(points, args.target, args.budget_minutes, rules)
    except (OSError, ValueError, TypeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not args.stream:
        print(json.dumps(result, indent=2, sort_keys=True))
    return int(args.fail_if_active and bool(result["active"]))


if __name__ == "__main__":
    sys.exit(main())
