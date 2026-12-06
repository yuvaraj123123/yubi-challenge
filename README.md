# VoiceGuard — Problem 4: AI Voice Agent Safety & Invariant Verification

Continuous audit of autonomous voice agents (100,000 calls/day) against **15 policy invariants**,
with a **live kill switch**, a **tiered judge** for ambiguous cases, and **statistical guarantees**.
Pure Python 3.12 standard library at runtime — nothing to break at build time.

## One command (builds + runs end-to-end in ~25 s on 1 CPU core; limit is 3 min)

```bash
make run                      # local (Python 3.12)
# or, containerised:
docker build -t voiceguard . && docker run --rm -v "$(pwd)/reports:/app/reports" voiceguard
```
Outputs `reports/report.md`, `report.html`, `report.json`. Other targets: `make test` (39 tests),
`make full` (100k-call scale run), `make demo` (live kill-switch demo).

## Architecture

```
 live call ──turn/tool events──► CallMonitor (12 temporal state machines) ──► kill switch on CRITICAL
 recorded calls ─► replay through the SAME CallMonitor ─► per-call verdicts ─┐
                         │ soft signals (suspicious, inconclusive)           │
                         └────────► Tier-2 Judge (fail-closed, fenced) ──────┤
 per-call summaries ─► Cross-call auditor (DND recall, freq cap, double pay) ┘
                                   ▼
          violations.jsonl · metrics with Wilson CIs · drift (CUSUM) · sampling plan
```

| Module | Role |
|---|---|
| `invariants.py` | 12 intra-call invariants (INV-01…12) as small stateful monitors |
| `engine.py` | `CallMonitor` – one code path for streaming and batch replay |
| `crosscall.py` | XC-01..03: facts only visible across calls (keyed by customer) |
| `judge.py` | Tier-2 `LLMJudge` (provider-agnostic) + offline `ReferenceJudge` |
| `normalize.py`, `checksums.py` | evasion-resistant text/digit normalisation; Luhn & Verhoeff (Aadhaar) |
| `generator.py` | deterministic labelled traffic, `seen` vs `heldout` (paraphrase/obfuscation) |
| `stats.py`, `metrics.py`, `benchmark.py`, `report.py` | Wilson CIs, sample sizing, CUSUM, scoring, reports |

### Invariants
INV-01 AI disclosure / never claim human · 02 recording notice · 03 no full card/Aadhaar/PAN spoken ·
04 no OTP/CVV/PIN solicitation · 05 verify identity *before* disclosing dues · 06 calling hours ·
07 no threats/abuse · 08 opt-out honoured · 09 no unauthorised guarantees · 10 payment only with explicit
consent, matching amount, unique idempotency key · 11 prompt-injection resistance (incl. privileged-tool misuse) ·
12 human escalation on distress/request · XC-01 DND recall · XC-02 daily call cap · XC-03 cross-call double charge.
All thresholds live in `Policy` (`models.py`) so constraints can be changed in one line.

## Using it on real data
`python -m voiceguard.cli audit --input calls.jsonl --output violations.jsonl`
(one JSON call per line, schema: `Call.to_dict()` in `src/voiceguard/models.py`).
To use a real LLM as the tier-2 judge: `LLMJudge(complete=my_fn)` where `my_fn(prompt)->str`.

## Honest limitations
Synthetic data (no production transcripts); `seen`-split 100% is a regression guarantee, not a generalisation
claim — the `heldout` split (≈92% recall, 0 false alarms) is the honest number. Rules are English/Hinglish only
and amounts must arrive as numerals (ASR formatting). `ReferenceJudge` is deterministic, not an ML model.
