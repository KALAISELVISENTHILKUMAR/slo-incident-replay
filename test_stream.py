"""Verify an open local pipe receives reports before EOF."""
import json
import pathlib
import selectors
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent


class StreamTests(unittest.TestCase):
    def test_live_flush_incident_and_recovery(self):
        with subprocess.Popen([sys.executable, ROOT / "slo_replay.py", "-", "--stream", "--fail-if-active"],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              text=True) as process, selectors.DefaultSelector() as ready:
            ready.register(process.stdout, selectors.EVENT_READ)
            try:
                process.stdin.write("minute,requests,errors\n")
                for minute in range(7):
                    process.stdin.write(f"{minute},200,{100 if minute < 3 else 0}\n")
                    process.stdin.flush()
                    self.assertTrue(ready.select(timeout=4), f"no live report at minute {minute}")
                    report = json.loads(process.stdout.readline())
                    self.assertEqual(report["last_minute"], minute)
                    if minute == 0:
                        self.assertEqual([(e["rule"], e["state"]) for e in report["events"]],
                                         [("fast", "firing"), ("slow", "firing")])
                    if minute == 5:
                        self.assertEqual([(e["rule"], e["state"]) for e in report["events"]],
                                         [("fast", "resolved")])
                        self.assertIn("slow", report["active"])
                for minute in range(7, 31):
                    process.stdin.write(f"{minute},200,0\n")
                    process.stdin.flush()
                    self.assertTrue(ready.select(timeout=4))
                    report = json.loads(process.stdout.readline())
                    if minute == 12:
                        self.assertEqual([(e["rule"], e["state"]) for e in report["events"]],
                                         [("slow", "resolved")])
                self.assertEqual(report["active"], {})
                process.stdin.close()
                self.assertEqual(process.wait(timeout=4), 0)
            finally:
                if process.poll() is None:
                    process.kill()

    def test_file_stream_and_eof_gate(self):
        result = subprocess.run([sys.executable, ROOT / "slo_replay.py", ROOT / "recovered.csv", "--stream"],
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        reports = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual(len(reports), 60)
        self.assertEqual(reports[-1]["budget"]["errors"], 550)
        result = subprocess.run([sys.executable, ROOT / "slo_replay.py", "-", "--stream", "--fail-if-active"],
                                input="minute,requests,errors\n0,200,100\n", text=True, capture_output=True)
        self.assertEqual(result.returncode, 1, result.stderr)

    def test_bad_row_omits_raw_fields_and_preserves_first_output(self):
        result = subprocess.run([sys.executable, ROOT / "slo_replay.py", "-", "--stream"],
                                input="minute,requests,errors\n0,200,0\n1,not-a-count,0\n",
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("CSV line 3", result.stderr)
        self.assertNotIn("not-a-count", result.stderr)
        self.assertEqual(len(result.stdout.splitlines()), 1)


if __name__ == "__main__":
    unittest.main()
