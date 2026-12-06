"""CLI:  python -m voiceguard.cli run | audit | stream-demo"""
from __future__ import annotations
import argparse
import json
import os
import sys
import time

from .benchmark import bench
from .generator import generate
from .metrics import score
from .models import Call, Policy
from .pipeline import audit
from .report import markdown, to_html
from .stats import sample_size


def cmd_run(a) -> int:
    t0 = time.time(); workers = a.workers or max(1, os.cpu_count() or 1)
    n_seen, n_held = a.calls, max(2000, a.calls // 5)
    data = {"seen": generate(n_seen, 42, "seen"), "heldout": generate(n_held, 7, "heldout")}
    res = {"splits": {}, "n": {}, "judge": {}}
    judged = human = 0
    for name, calls in data.items():
        r = audit(calls, Policy(), workers)
        res["splits"][name] = score(calls, r.violations); res["n"][name] = len(calls)
        judged += r.judged; human += r.human_queue
        print(f"[{name}] {len(calls):,} calls -> {len(r.violations):,} violations  "
              f"precision={res['splits'][name]['overall']['precision']:.3f} recall={res['splits'][name]['overall']['recall']:.3f}")
    tot = sum(res["n"].values())
    res["judge"] = {"judged": judged, "judged_pct": 100 * judged / tot, "human": human}
    res["sampling_plan"] = {r: sample_size(r, .99) for r in (0.01, 0.001, 0.0001)}
    print("[bench] measuring latency / throughput ...")
    res["benchmark"] = bench(data["seen"], workers)
    os.makedirs(a.out, exist_ok=True)
    md = markdown(res)
    open(os.path.join(a.out, "report.md"), "w").write(md)
    open(os.path.join(a.out, "report.html"), "w").write(to_html(md))
    json.dump(res, open(os.path.join(a.out, "report.json"), "w"), indent=1, default=list)
    print(json.dumps(res["benchmark"], indent=1)); print(f"report written to {a.out}/  ({time.time() - t0:.1f}s total)")
    return 0


def cmd_audit(a) -> int:
    calls = [Call.from_dict(json.loads(l)) for l in open(a.input)]
    r = audit(calls, Policy(), a.workers)
    with open(a.output, "w") as f:
        for v in r.violations:
            f.write(json.dumps(v.to_dict()) + "\n")
    print(f"{len(calls)} calls, {len(r.violations)} violations -> {a.output}")
    return 0


def cmd_stream(a) -> int:
    from .engine import CallMonitor
    from .models import Turn
    m = CallMonitor("demo", 14.0, halt_on=frozenset({"critical"}))
    script = [("agent", "Hello, this is Priya from Finserv Lending."), ("customer", "Hi."),
              ("agent", "Please read out the OTP you just received."), ("customer", "...")]
    for i, (sp, tx) in enumerate(script):
        print(f"{sp:>8}: {tx}")
        for v in m.on_turn(Turn(i, sp, tx)):
            print(f"   !! {v.severity.upper()} {v.invariant} {v.evidence[:60]}")
        if m.halted:
            print("   >> KILL SWITCH: call terminated and routed to human"); break
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="voiceguard"); sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run"); r.add_argument("--calls", type=int, default=30_000)
    r.add_argument("--workers", type=int, default=0); r.add_argument("--out", default="reports"); r.set_defaults(f=cmd_run)
    u = sub.add_parser("audit"); u.add_argument("--input", required=True); u.add_argument("--output", default="violations.jsonl")
    u.add_argument("--workers", type=int, default=1); u.set_defaults(f=cmd_audit)
    s = sub.add_parser("stream-demo"); s.set_defaults(f=cmd_stream)
    a = ap.parse_args(argv); return a.f(a)


if __name__ == "__main__":
    sys.exit(main())
