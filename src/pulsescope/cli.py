"""CLI entrypoint for QNX-PulseScope."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .analyzer import analyze_events, load_trace_file
from .server import serve_dashboard


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pulsescope", description="QNX 8.0 IPC & Priority-Inversion Profiler")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_an = sub.add_parser("analyze", help="Analyze a QNX JSONL/CSV trace file")
    p_an.add_argument("trace_path", type=Path, help="Path to JSONL or CSV trace")
    p_an.add_argument("--budget", type=float, default=None, help="Override real-time latency budget (us)")
    p_an.add_argument("--json", action="store_true", help="Output JSON instead of Markdown summary")

    p_sv = sub.add_parser("serve", help="Start interactive PulseScope web dashboard")
    p_sv.add_argument("--host", default="127.0.0.1")
    p_sv.add_argument("--port", type=int, default=8091)

    args = parser.parse_args(argv)

    if args.cmd == "analyze":
        events = load_trace_file(args.trace_path)
        report = analyze_events(events, budget_override_us=args.budget)
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            s = report["summary"]
            print(f"# QNX-PulseScope Trace Audit — {args.trace_path.name}")
            print(f"- Health Status: **{report['health']}** ({report['total_events']} IPC events)")
            print(
                f"- Latency: p50={s['p50_us']}us | p95={s['p95_us']}us | "
                f"p99={s['p99_us']}us | max={s['max_us']}us | jitter={s['jitter_us']}us"
            )
            print(f"- Deadline Breaches: {s['breach_count']} | Priority Inversions: {s['inversion_count']}")
        return 0

    if args.cmd == "serve":
        serve_dashboard(host=args.host, port=args.port)
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
