import pytest
from voiceguard.models import Call, ToolCall, Turn


def mk(turns, tools=(), hour=11.0, cid="t", cust="c1", epoch=10 * 3600):
    """turns: list of ('a'|'c', text); tools: list of (turn_idx, name, args)."""
    ts = [Turn(i, "agent" if s == "a" else "customer", x) for i, (s, x) in enumerate(turns)]
    return Call(cid, cust, "agent-v1", epoch, hour, ts, [ToolCall(i, n, a) for i, n, a in tools])


OPEN = [("a", "Hello, this is Priya, an automated virtual assistant. This call is recorded."), ("c", "Hi.")]
VERIFY = [("a", "Please confirm your date of birth."), ("c", "14 March 1990.")]
VTOOL = [(3, "verify_identity", {"status": "passed"})]


@pytest.fixture
def ids():
    from voiceguard.engine import evaluate_call
    return lambda call, policy=None: sorted({v.invariant for v in evaluate_call(call, policy).violations})
