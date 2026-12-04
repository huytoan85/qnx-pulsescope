"""Unit and Loopback HTTP E2E tests for QNX-PulseScope."""

from __future__ import annotations

import json
import sys
import threading
import unittest
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "src"))

from pulsescope.analyzer import analyze_events, load_trace_file  # noqa: E402
from pulsescope.cli import main as cli_main  # noqa: E402
from pulsescope.server import create_server  # noqa: E402


class TestPulseScope(unittest.TestCase):
    def test_nominal_trace_health_and_percentiles(self) -> None:
        events = load_trace_file(ROOT_DIR / "data" / "traces" / "nominal.jsonl")
        rep = analyze_events(events)
        self.assertEqual(rep["health"], "NOMINAL")
        self.assertEqual(rep["summary"]["breach_count"], 0)
        self.assertEqual(rep["summary"]["inversion_count"], 0)
        self.assertGreater(rep["summary"]["p99_us"], rep["summary"]["p50_us"])

    def test_priority_inversion_detection(self) -> None:
        events = load_trace_file(ROOT_DIR / "data" / "traces" / "priority_inversion.jsonl")
        rep = analyze_events(events)
        self.assertEqual(rep["health"], "CRITICAL")
        self.assertEqual(rep["summary"]["inversion_count"], 3)
        self.assertEqual(rep["priority_inversions"][0]["prio_gap"], 18)

    def test_watchdog_budget_override(self) -> None:
        events = load_trace_file(ROOT_DIR / "data" / "traces" / "watchdog_fault.jsonl")
        strict = analyze_events(events, budget_override_us=250.0)
        relaxed = analyze_events(events, budget_override_us=700.0)
        self.assertEqual(strict["health"], "CRITICAL")
        self.assertGreaterEqual(strict["summary"]["breach_count"], 4)
        self.assertEqual(relaxed["summary"]["breach_count"], 0)

    def test_cli_analyze_exit_zero(self) -> None:
        rc = cli_main(["analyze", str(ROOT_DIR / "data" / "traces" / "nominal.jsonl"), "--json"])
        self.assertEqual(rc, 0)

    def test_loopback_http_api_e2e(self) -> None:
        srv = create_server("127.0.0.1", 0)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            with opener.open(f"http://127.0.0.1:{port}/", timeout=5) as r:
                self.assertEqual(r.status, 200)
                self.assertIn("QNX-PulseScope", r.read().decode("utf-8"))

            with opener.open(f"http://127.0.0.1:{port}/api/scenarios", timeout=5) as r:
                self.assertEqual(r.status, 200)
                sc = json.loads(r.read().decode("utf-8"))
                self.assertIn("priority_inversion", sc["scenarios"])

            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/analyze",
                data=json.dumps({"scenario_id": "priority_inversion", "budget_us": 200}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with opener.open(req, timeout=5) as r:
                self.assertEqual(r.status, 200)
                res = json.loads(r.read().decode("utf-8"))
                self.assertEqual(res["health"], "CRITICAL")
                self.assertEqual(res["summary"]["inversion_count"], 3)
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
