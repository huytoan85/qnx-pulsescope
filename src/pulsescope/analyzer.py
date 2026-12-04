"""Core deterministic parser and analyzer for QNX 8.0 Neutrino IPC traces."""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Any


def load_trace_file(path: Path | str) -> list[dict[str, Any]]:
    """Load JSONL or CSV trace events produced by qnx_pulsescope_probe or tracelogger."""
    p = Path(path)
    text = p.read_text(encoding="utf-8").strip()
    if not text:
        return []

    if p.suffix.lower() == ".csv":
        events: list[dict[str, Any]] = []
        reader = csv.DictReader(text.splitlines())
        for row in reader:
            events.append(_normalize_event(row))
        return events

    events = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        events.append(_normalize_event(json.loads(line)))
    return events


def _normalize_event(raw: dict[str, Any]) -> dict[str, Any]:
    return {
        "seq": int(raw.get("seq", 0)),
        "channel": str(raw.get("channel") or "default"),
        "event": str(raw.get("event") or "MsgSend"),
        "client_prio": int(raw.get("client_prio", 10)),
        "server_prio": int(raw.get("server_prio", 10)),
        "inherited_prio": int(raw.get("inherited_prio", raw.get("server_prio", 10))),
        "latency_us": float(raw.get("latency_us", 0.0)),
        "budget_us": float(raw.get("budget_us", 250.0)),
    }


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return round(sorted_vals[0], 2)
    rank = (pct / 100.0) * (len(sorted_vals) - 1)
    lo = math.floor(rank)
    hi = math.ceil(rank)
    if lo == hi:
        return round(sorted_vals[lo], 2)
    frac = rank - lo
    val = sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac
    return round(val, 2)


def analyze_events(events: list[dict[str, Any]], budget_override_us: float | None = None) -> dict[str, Any]:
    """Compute latency percentiles, deadline breaches, jitter, and priority inversions."""
    if not events:
        return {
            "total_events": 0,
            "health": "EMPTY",
            "summary": {},
            "priority_inversions": [],
            "deadline_breaches": [],
            "channels": [],
            "histogram": [],
            "events": [],
        }

    normalized = [_normalize_event(e) for e in events]
    latencies = sorted(e["latency_us"] for e in normalized)
    mean_us = round(sum(latencies) / len(latencies), 2)
    p50_us = _percentile(latencies, 50.0)
    p95_us = _percentile(latencies, 95.0)
    p99_us = _percentile(latencies, 99.0)
    max_us = round(latencies[-1], 2)
    jitter_us = round(p99_us - p50_us, 2)

    priority_inversions: list[dict[str, Any]] = []
    deadline_breaches: list[dict[str, Any]] = []
    by_channel: dict[str, list[dict[str, Any]]] = {}

    for ev in normalized:
        eff_budget = float(budget_override_us) if budget_override_us is not None else ev["budget_us"]
        ev_copy = {**ev, "budget_us": eff_budget, "breached": ev["latency_us"] > eff_budget}
        by_channel.setdefault(ev["channel"], []).append(ev_copy)

        if ev["client_prio"] > ev["inherited_prio"]:
            priority_inversions.append({
                "seq": ev["seq"],
                "channel": ev["channel"],
                "client_prio": ev["client_prio"],
                "server_prio": ev["server_prio"],
                "inherited_prio": ev["inherited_prio"],
                "prio_gap": ev["client_prio"] - ev["inherited_prio"],
                "latency_us": ev["latency_us"],
                "remediation": (
                    "Enable QNX _NTO_CHF_FIXED_PRIO=0 / priority inheritance on receiver thread "
                    "or raise server pool base priority."
                ),
            })

        if ev["latency_us"] > eff_budget:
            deadline_breaches.append({
                "seq": ev["seq"],
                "channel": ev["channel"],
                "latency_us": ev["latency_us"],
                "budget_us": eff_budget,
                "over_by_us": round(ev["latency_us"] - eff_budget, 2),
            })

    channels_out: list[dict[str, Any]] = []
    for ch_name, ch_events in sorted(by_channel.items()):
        ch_lats = sorted(x["latency_us"] for x in ch_events)
        channels_out.append({
            "channel": ch_name,
            "count": len(ch_events),
            "p50_us": _percentile(ch_lats, 50.0),
            "p99_us": _percentile(ch_lats, 99.0),
            "max_us": round(ch_lats[-1], 2),
            "breaches": sum(1 for x in ch_events if x["breached"]),
        })

    # 6-bucket latency histogram
    edges = [(0, 50), (50, 100), (100, 200), (200, 350), (350, 600), (600, 100000)]
    labels = ["0-50µs", "50-100µs", "100-200µs", "200-350µs", "350-600µs", ">600µs"]
    histogram = []
    for idx, (lo, hi) in enumerate(edges):
        cnt = sum(1 for v in latencies if lo <= v < hi)
        histogram.append({"bucket": labels[idx], "count": cnt})

    if priority_inversions or len(deadline_breaches) >= 3:
        health = "CRITICAL"
    elif deadline_breaches or p99_us > 220.0:
        health = "WARNING"
    else:
        health = "NOMINAL"

    return {
        "total_events": len(normalized),
        "health": health,
        "summary": {
            "mean_us": mean_us,
            "p50_us": p50_us,
            "p95_us": p95_us,
            "p99_us": p99_us,
            "max_us": max_us,
            "jitter_us": jitter_us,
            "breach_count": len(deadline_breaches),
            "inversion_count": len(priority_inversions),
        },
        "priority_inversions": priority_inversions,
        "deadline_breaches": deadline_breaches,
        "channels": channels_out,
        "histogram": histogram,
        "events": normalized,
    }
