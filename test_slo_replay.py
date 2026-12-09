"""CLI integration tests plus an exact rolling-window boundary check."""
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

from slo_engine import Observation, RollingWindow

ROOT = pathlib.Path(__file__).resolve().parent


class EntryPointTest(unittest.TestCase):
    def run_csv(self, data, *args):
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "traffic.csv"
            path.write_text(data)
            return subprocess.run([sys.executable, ROOT / "slo_replay.py", path, *args],
                                  capture_output=True, text=True)

    def replay(self, scenario, *args):
        data = subprocess.check_output([sys.executable, ROOT / "generate.py", "--scenario", scenario],
                                       text=True)
        return self.run_csv(data, *args)

    def test_recovered_incident_has_both_rule_transitions(self):
        result = self.replay("recovered", "--rules", str(ROOT / "rules.json"), "--fail-if-active")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["active"], {})
        states = {(e["rule"], e["state"]): e["minute"] for e in report["events"]}
        self.assertEqual(states, {("fast", "firing"): 23, ("fast", "resolved"): 32,
                                  ("slow", "firing"): 22, ("slow", "resolved"): 38})
        self.assertEqual(report["budget"]["errors"], 550)

    def test_active_incident_can_fail_pipeline(self):
        result = self.replay("active", "--fail-if-active")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(set(json.loads(result.stdout)["active"]), {"fast", "slow"})

    def test_no_traffic_is_unknown(self):
        result = self.replay("no-traffic")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["events"], [])
        self.assertIsNone(report["budget"]["consumed_fraction"])

    def test_reject_out_of_order_rows(self):
        result = self.run_csv("minute,requests,errors\n1,10,0\n1,10,0\n")
        self.assertEqual(result.returncode, 2)
        self.assertIn("strictly increasing", result.stderr)

    def test_reject_impossible_counts(self):
        result = self.run_csv("minute,requests,errors\n1,10,11\n")
        self.assertEqual(result.returncode, 2)
        self.assertIn("CSV line 2", result.stderr)

    def test_exact_left_boundary_eviction(self):
        window = RollingWindow(3)
        window.track(Observation(4, 100, 9))
        window.track(Observation(6, 50, 0))
        self.assertEqual(window.requests, 150)
        window.track(Observation(7, 7, 1))
        self.assertEqual((window.requests, window.errors), (57, 1))


if __name__ == "__main__":
    unittest.main()
