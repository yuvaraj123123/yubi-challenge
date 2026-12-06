"""Latency / throughput measurement (wall clock, perf_counter)."""
from __future__ import annotations
import os
import platform
import statistics
import time

from .engine import evaluate_call
from .models import Call
from .pipeline import audit


def bench(calls: list[Call], workers: int) -> dict:
    lat = []
    for c in calls[:20000]:
        t = time.perf_counter(); evaluate_call(c); lat.append((time.perf_counter() - t) * 1e6)
    lat.sort()
    pct = lambda q: lat[min(len(lat) - 1, int(q * len(lat)))]
    t0 = time.perf_counter(); audit(calls, workers=1); single = time.perf_counter() - t0
    if workers > 1:
        t0 = time.perf_counter(); audit(calls, workers=workers); multi = time.perf_counter() - t0
    else:
        multi = single
    avg_turns = statistics.mean(len(c.turns) for c in calls[:2000])
    return {
        "env": {"python": platform.python_version(), "cpu_count": os.cpu_count(), "workers": workers,
                "machine": platform.machine(), "calls": len(calls), "avg_turns_per_call": round(avg_turns, 1)},
        "per_call_latency_us": {"p50": round(pct(.5), 1), "p95": round(pct(.95), 1), "p99": round(pct(.99), 1), "max": round(lat[-1], 1)},
        "per_turn_latency_us_p50": round(pct(.5) / avg_turns, 1),
        "single_core": {"seconds": round(single, 2), "calls_per_s": round(len(calls) / single)},
        "parallel": {"seconds": round(multi, 2), "calls_per_s": round(len(calls) / multi)},
        "headroom_vs_100k_per_day": round((len(calls) / min(single, multi)) / (100_000 / 86_400)),
    }
