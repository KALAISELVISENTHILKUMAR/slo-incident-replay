"""Replay synthetic per-minute request events against configurable SLO rules."""
import argparse
import csv
import json
import sys

from slo_engine import Observation, Rule, simulate


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames != ["minute", "requests", "errors"]:
            raise ValueError("CSV header must be minute,requests,errors")
        for row in reader:
            if None in row or any(v is None for v in row.values()):
                raise ValueError(f"wrong field count on CSV line {reader.line_num}")
            try:
                yield Observation(*(int(row[key]) for key in reader.fieldnames))
            except ValueError as exc:
                raise ValueError(f"CSV line {reader.line_num}: {exc}") from exc


STOCK = (Rule("fast", 3, 10, 8, 100), Rule("slow", 10, 30, 3, 100))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("traffic_csv")
    parser.add_argument("--target", type=float, default=0.99)
    parser.add_argument("--budget-minutes", type=int, default=60)
    parser.add_argument("--rules", help="JSON file: list of rule objects overriding built-in rules")
    parser.add_argument("--fail-if-active", action="store_true")
    args = parser.parse_args(argv)
    try:
        rules = STOCK
        if args.rules:
            with open(args.rules, encoding="utf-8") as source:
                rules = [Rule(**mapping) for mapping in json.load(source)]
        result = simulate(read_csv(args.traffic_csv), args.target, args.budget_minutes, rules)
    except (OSError, ValueError, TypeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return int(args.fail_if_active and bool(result["active"]))


if __name__ == "__main__":
    sys.exit(main())
