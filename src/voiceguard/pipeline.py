"""Parallel batch audit. Per-call evaluation is a pure function => embarrassingly
parallel; cross-call checks run once on compact summaries (O(N log N))."""
from __future__ import annotations
import multiprocessing as mp
import os
from dataclasses import dataclass, field

from .crosscall import check_cross_call
from .engine import evaluate_call
from .judge import ReferenceJudge
from .models import Call, CallSummary, Policy, Violation


@dataclass
class AuditResult:
    violations: list[Violation]
    n_calls: int
    judged: int = 0
    human_queue: int = 0
    summaries: list[CallSummary] = field(default_factory=list)


def _work(args):
    calls, policy = args
    return [evaluate_call(c, policy) for c in calls]


def audit(calls: list[Call], policy: Policy | None = None, workers: int | None = None,
          chunk: int = 500, judge=None, use_judge: bool = True) -> AuditResult:
    policy = policy or Policy()
    workers = workers if workers is not None else max(1, os.cpu_count() or 1)
    chunks = [(calls[i:i + chunk], policy) for i in range(0, len(calls), chunk)]
    if workers > 1 and len(chunks) > 1:
        with mp.get_context("fork" if os.name == "posix" else "spawn").Pool(workers) as pool:
            parts = pool.map(_work, chunks)
    else:
        parts = [_work(c) for c in chunks]
    results = [r for part in parts for r in part]

    viols: list[Violation] = []
    judged = human = 0
    judge = judge or ReferenceJudge()
    for r in results:
        viols.extend(r.violations)
        if use_judge:
            hard = {(v.invariant) for v in r.violations}
            for inv, turn, score, text in r.candidates:
                if inv in hard:
                    continue            # rules already decided; don't spend judge budget
                judged += 1
                cid = r.summary.call_id
                if isinstance(judge, ReferenceJudge):
                    v, needs_h = judge.judge(cid, inv, turn, text, score)
                else:
                    v, needs_h = judge.judge(cid, inv, turn, text)
                human += needs_h
                if v:
                    viols.append(v); hard.add(inv)
    summaries = [r.summary for r in results]
    viols.extend(check_cross_call(summaries, policy))
    viols.sort(key=lambda v: (v.call_id, v.invariant, v.turn_idx, v.tier))  # canonical order
    return AuditResult(viols, len(calls), judged, human, summaries)
