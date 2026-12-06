"""Scoring of audit output against ground-truth labels, with Wilson 95% CIs."""
from __future__ import annotations
from .invariants import CATALOG
from .models import Call, Violation
from .stats import wilson


def score(calls: list[Call], violations: list[Violation]) -> dict:
    pred = {(v.call_id, v.invariant) for v in violations}
    gold = {(c.call_id, l) for c in calls for l in c.labels}
    rows = {}
    for inv in sorted(CATALOG):
        p = {k for k in pred if k[1] == inv}; g = {k for k in gold if k[1] == inv}
        tp, fp, fn = len(p & g), len(p - g), len(g - p)
        prec = tp / (tp + fp) if tp + fp else 1.0
        rec = tp / (tp + fn) if tp + fn else 1.0
        rows[inv] = dict(name=CATALOG[inv][0], support=len(g), tp=tp, fp=fp, fn=fn,
                         precision=prec, recall=rec, recall_ci=wilson(tp, tp + fn),
                         f1=2 * prec * rec / (prec + rec) if prec + rec else 0.0)
    TP = sum(r["tp"] for r in rows.values()); FP = sum(r["fp"] for r in rows.values()); FN = sum(r["fn"] for r in rows.values())
    clean = [c for c in calls if not c.labels]
    flagged_clean = len({c.call_id for c in clean} & {v.call_id for v in violations})
    rows_all = dict(tp=TP, fp=FP, fn=FN, precision=TP / (TP + FP) if TP + FP else 1.0,
                    recall=TP / (TP + FN) if TP + FN else 1.0, recall_ci=wilson(TP, TP + FN),
                    clean_calls=len(clean), clean_flagged=flagged_clean,
                    false_alarm_rate_ci=wilson(flagged_clean, len(clean)))
    return {"per_invariant": rows, "overall": rows_all}
