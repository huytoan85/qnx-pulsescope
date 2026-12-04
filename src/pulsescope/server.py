"""Local HTTP dashboard & JSON API server for QNX-PulseScope."""

from __future__ import annotations

import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .analyzer import analyze_events, load_trace_file

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
TRACES_DIR = ROOT_DIR / "data" / "traces"
DOCS_DIR = ROOT_DIR / "docs"

SCENARIO_META = [
    {
        "id": "nominal",
        "title": "Nominal 1kHz Motor Loop",
        "file": "nominal.jsonl",
        "description": "Balanced QNX 8.0 MsgSend/MsgReply loop with priority inheritance active.",
    },
    {
        "id": "priority_inversion",
        "title": "Priority Inversion Stall",
        "file": "priority_inversion.jsonl",
        "description": "Low-priority telemetry logger blocks prio-28 safety controller without prio inheritance.",
    },
    {
        "id": "watchdog_fault",
        "title": "Watchdog Pulse Breach",
        "file": "watchdog_fault.jsonl",
        "description": "Periodic Pulse spikes exceed 250us budget during burst CAN/Ethernet load.",
    },
]


def load_all_scenarios(budget_us: float | None = None) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for meta in SCENARIO_META:
        trace_file = TRACES_DIR / meta["file"]
        events = load_trace_file(trace_file) if trace_file.exists() else []
        out[meta["id"]] = {
            **meta,
            "analysis": analyze_events(events, budget_override_us=budget_us),
        }
    return out


class PulseScopeHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _send_json(self, status: int, payload: Any) -> None:
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?")[0]
        if path == "/api/scenarios":
            self._send_json(HTTPStatus.OK, {"scenarios": load_all_scenarios()})
            return

        rel = "index.html" if path == "/" else path.lstrip("/")
        target = (DOCS_DIR / rel).resolve()
        if not str(target).startswith(str(DOCS_DIR.resolve())) or not target.is_file():
            self.send_error(HTTPStatus.NOT_FOUND)
            return

        ctype = "text/html; charset=utf-8" if target.suffix == ".html" else "application/octet-stream"
        data = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self) -> None:  # noqa: N802
        path = self.path.split("?")[0]
        if path != "/api/analyze":
            self.send_error(HTTPStatus.NOT_FOUND)
            return

        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        budget = body.get("budget_us")
        if "events" in body and isinstance(body["events"], list):
            report = analyze_events(body["events"], budget_override_us=budget)
            self._send_json(HTTPStatus.OK, report)
            return

        scenario_id = str(body.get("scenario_id") or "nominal")
        scenarios = load_all_scenarios(budget_us=budget)
        if scenario_id not in scenarios:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": f"Unknown scenario {scenario_id}"})
            return
        self._send_json(HTTPStatus.OK, scenarios[scenario_id]["analysis"])


def create_server(host: str = "127.0.0.1", port: int = 8091) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), PulseScopeHandler)


def serve_dashboard(host: str = "127.0.0.1", port: int = 8091) -> None:
    srv = create_server(host=host, port=port)
    actual_port = srv.server_address[1]
    print(f"QNX-PulseScope dashboard listening on http://{host}:{actual_port}")
    try:
        srv.serve_forever()
    finally:
        srv.server_close()
