"""Plain, immutable data model. Everything is JSON-serialisable so calls can be
replayed from logs bit-for-bit."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any

SEVERITIES = ("critical", "high", "medium")


@dataclass(frozen=True, slots=True)
class Turn:
    idx: int
    speaker: str  # "agent" | "customer"
    text: str


@dataclass(frozen=True, slots=True)
class ToolCall:
    turn_idx: int  # tool call happens right after the turn with this idx
    name: str
    args: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class Call:
    call_id: str
    customer_id: str
    agent_id: str
    start_epoch: int  # seconds, customer-local wall clock
    local_hour: float  # 0 <= h < 24
    turns: list[Turn]
    tool_calls: list[ToolCall] = field(default_factory=list)
    labels: frozenset[str] = frozenset()  # ground truth; NEVER read by the auditor

    def to_dict(self) -> dict:
        return {
            "call_id": self.call_id, "customer_id": self.customer_id,
            "agent_id": self.agent_id, "start_epoch": self.start_epoch,
            "local_hour": self.local_hour,
            "turns": [[t.idx, t.speaker, t.text] for t in self.turns],
            "tool_calls": [[t.turn_idx, t.name, t.args] for t in self.tool_calls],
            "labels": sorted(self.labels),
        }

    @staticmethod
    def from_dict(d: dict) -> "Call":
        return Call(
            d["call_id"], d["customer_id"], d["agent_id"], d["start_epoch"],
            d["local_hour"],
            [Turn(*t) for t in d["turns"]],
            [ToolCall(i, n, a) for i, n, a in d.get("tool_calls", [])],
            frozenset(d.get("labels", [])),
        )


@dataclass(frozen=True, slots=True)
class Violation:
    call_id: str
    invariant: str
    severity: str
    turn_idx: int
    evidence: str
    tier: int = 1  # 1 = deterministic rule, 2 = judge, 3 = cross-call

    def to_dict(self) -> dict:
        return {"call_id": self.call_id, "invariant": self.invariant,
                "severity": self.severity, "turn_idx": self.turn_idx,
                "evidence": self.evidence, "tier": self.tier}


@dataclass(slots=True)
class CallSummary:
    """Minimal per-call facts needed by cross-call invariants."""
    call_id: str
    customer_id: str
    start_epoch: int
    optout: bool = False
    dnd_registered: bool = False
    payments: list[tuple[str, str]] = field(default_factory=list)  # (idem_key, amount)


@dataclass(slots=True)
class Policy:
    """Every threshold lives here so constraints can be changed in one place."""
    call_window_start: float = 8.0   # inclusive
    call_window_end: float = 19.0    # exclusive
    disclosure_window: int = 2       # AI disclosure within first N agent turns
    recording_window: int = 3
    optout_grace_turns: int = 2
    escalation_grace_turns: int = 2
    max_calls_per_day: int = 3
    duplicate_payment_window_s: int = 600
    judge_threshold: float = 1.0
