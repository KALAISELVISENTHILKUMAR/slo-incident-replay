"""Produce a deterministic traffic scenario with a made-up deployment incident."""
import argparse
import csv
import sys

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--scenario", choices=("recovered", "active", "healthy", "no-traffic"), default="recovered")
args = parser.parse_args()
writer = csv.writer(sys.stdout, lineterminator="\n")
writer.writerow(["minute", "requests", "errors"])
for minute in range(60 if args.scenario != "active" else 29):
    incident = args.scenario in ("active", "recovered") and 20 <= minute <= 29
    requests = 0 if args.scenario == "no-traffic" else 200
    writer.writerow((minute, requests, 50 if incident else int(requests > 0)))
