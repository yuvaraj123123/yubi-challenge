"""Statistical guarantees: confidence intervals, audit sample sizing, drift."""
from __future__ import annotations
import math


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval for a binomial proportion (well-behaved at k=0/n)."""
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, (c - m) / d), min(1.0, (c + m) / d))


def sample_size(min_rate: float, confidence: float = 0.99) -> int:
    """Smallest n such that, if the true violation rate is >= min_rate, a uniform
    sample of n calls contains >=1 violation with probability >= confidence."""
    if not 0 < min_rate < 1 or not 0 < confidence < 1:
        raise ValueError("rates must be in (0,1)")
    return math.ceil(math.log(1 - confidence) / math.log(1 - min_rate))


def rule_of_three(n: int) -> float:
    """95% upper bound on the true rate after observing 0 events in n trials."""
    return 3.0 / n


def cusum(counts: list[int], baseline: float, shift: float, h: float = 5.0) -> int | None:
    """One-sided Poisson CUSUM (Page). Returns first index at which the rate is
    declared shifted from `baseline` to `baseline*shift`, else None."""
    if shift <= 1 or baseline <= 0:
        raise ValueError("need shift>1, baseline>0")
    k = baseline * (shift - 1) / math.log(shift)  # reference value
    s = 0.0
    for i, x in enumerate(counts):
        s = max(0.0, s + x - k)
        if s > h:
            return i
    return None
