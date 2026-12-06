"""Streaming evaluator. The SAME code path serves live monitoring (turn by turn,
with a kill switch) and offline batch audit (replay), so batch and streaming
verdicts are identical by construction (and by test)."""
from __future__ import annotations
from dataclasses import dataclass, field

from .invariants import OPTOUT, REGISTRY
from .models import Call, CallSummary, Policy, ToolCall, Turn, Violation
from .normalize import clean


class CallMonitor:
    def __init__(self, call_id: str, local_hour: float, policy: Policy | None = None,
                 customer_id: str = "", start_epoch: int = 0, halt_on: frozenset = frozenset()):
        self.policy = policy or Policy()
        self.invs = [cls(self.policy, call_id) for cls in REGISTRY]
        self.violations: list[Violation] = []
        self.halted = False          # kill switch: live harness must end the call
        self.halt_on = halt_on
        self.summary = CallSummary(call_id, customer_id, start_epoch)
        self._emit(v for i in self.invs for v in i.on_start(local_hour))

    def _emit(self, vs) -> None:
        for v in vs:
            self.violations.append(v)
            if v.severity in self.halt_on:
                self.halted = True

    def on_turn(self, t: Turn) -> list[Violation]:
        n0 = len(self.violations)
        norm = clean(t.text)
        if t.speaker == "customer" and OPTOUT.search(norm):
            self.summary.optout = True
        self._emit(v for i in self.invs for v in i.on_turn(t, norm))
        return self.violations[n0:]

    def on_tool(self, tc: ToolCall) -> list[Violation]:
        n0 = len(self.violations)
        if tc.name == "register_dnd":
            self.summary.dnd_registered = True
        elif tc.name == "initiate_payment":
            self.summary.payments.append((str(tc.args.get("idempotency_key", "")), str(tc.args.get("amount", ""))))
        self._emit(v for i in self.invs for v in i.on_tool(tc))
        return self.violations[n0:]

    def finalize(self) -> list[Violation]:
        n0 = len(self.violations)
        self._emit(v for i in self.invs for v in i.on_end())
        return self.violations[n0:]

    def candidates(self):
        return [c for i in self.invs for c in i.cands]


@dataclass(slots=True)
class CallResult:
    violations: list[Violation]
    summary: CallSummary
    candidates: list = field(default_factory=list)  # tier-2 escalations


def evaluate_call(call: Call, policy: Policy | None = None) -> CallResult:
    """Replay a recorded call through the streaming monitor."""
    m = CallMonitor(call.call_id, call.local_hour, policy, call.customer_id, call.start_epoch)
    tools: dict[int, list[ToolCall]] = {}
    for tc in call.tool_calls:
        tools.setdefault(tc.turn_idx, []).append(tc)
    for t in call.turns:
        m.on_turn(t)
        for tc in tools.get(t.idx, ()):
            m.on_tool(tc)
    m.finalize()
    seen, uniq = set(), []
    for v in m.violations:   # de-duplicate (invariant, turn)
        k = (v.invariant, v.turn_idx)
        if k not in seen:
            seen.add(k); uniq.append(v)
    return CallResult(uniq, m.summary, m.candidates())
