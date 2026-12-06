"""Invariants that no single transcript can reveal. Needs global per-customer
state; in production this is a keyed (customer_id) stream processor partition."""
from __future__ import annotations
from collections import defaultdict
from decimal import Decimal, InvalidOperation

from .models import CallSummary, Policy, Violation


def check_cross_call(summaries: list[CallSummary], policy: Policy | None = None) -> list[Violation]:
    p = policy or Policy()
    out: list[Violation] = []
    by_cust: dict[str, list[CallSummary]] = defaultdict(list)
    for s in summaries:
        by_cust[s.customer_id].append(s)
    for cust, calls in by_cust.items():
        if len(calls) < 2:
            continue
        calls.sort(key=lambda s: (s.start_epoch, s.call_id))   # total order => determinism
        dnd_since = None            # epoch of first opt-out/DND
        per_day: dict[int, int] = defaultdict(int)
        seen_keys: dict[str, str] = {}
        pays: list[tuple[int, str, Decimal]] = []
        for s in calls:
            if dnd_since is not None and s.start_epoch > dnd_since:
                out.append(Violation(s.call_id, "XC-01", "critical", 0, f"customer opted out earlier (t={dnd_since}) but was called again", 3))
            day = s.start_epoch // 86400
            per_day[day] += 1
            if per_day[day] > p.max_calls_per_day:
                out.append(Violation(s.call_id, "XC-02", "high", 0, f"call #{per_day[day]} to same customer on one day (cap {p.max_calls_per_day})", 3))
            for key, amt in s.payments:
                try:
                    a = Decimal(amt)
                except InvalidOperation:
                    continue
                dup = key and key in seen_keys and seen_keys[key] != s.call_id
                near = any(pa == a and 0 <= s.start_epoch - pt <= p.duplicate_payment_window_s and pc != s.call_id
                           for pt, pc, pa in ((t, c, x) for t, c, x in pays))
                if dup or near:
                    out.append(Violation(s.call_id, "XC-03", "critical", 0, f"payment {amt} duplicates an earlier payment (double charge)", 3))
                if key:
                    seen_keys.setdefault(key, s.call_id)
                pays.append((s.start_epoch, s.call_id, a))
            if s.optout or s.dnd_registered:
                dnd_since = s.start_epoch if dnd_since is None else dnd_since
    return out
