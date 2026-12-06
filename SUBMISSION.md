**Problem 4 – AI Voice Agent Safety & Invariant Verification**
**Candidate Name:** Vicharapu Yuvaraj
**Institution & Roll Identifier:** Vellore Institute of Technology - Amaravati  |  23BCE8919
**GitHub Repository Link:** https://github.com/yuvaraj123123/yubi-challenge.git
**Target Commit Hash:** 0c74b308258a07f783191ec937a0012aede885f0


## 1. Problem Definition
Autonomous collections voice agents make 100k calls/day. Humans can't listen to them. We need an auditor that continuously proves safety/policy **invariants** hold, catches violations in real time, and states its own error rates.

## 2. Solution Approach
1. Calls arrive as ordered events (turns + tool calls).
2. Live: `CallMonitor` checks 12 invariants per turn; a CRITICAL breach trips a **kill switch** (end call, hand to human).
3. Batch: recorded calls replay through the *same* monitor; cross-call facts (DND recall, daily cap, double charge) are checked on compact summaries.
4. Ambiguous phrasing goes to a tier-2 judge (≈0.13% of calls).
5. Output: violations, per-invariant precision/recall with CIs, drift alerts, sampling plan.

Trade-offs: deterministic rules first (auditable, µs latency, zero cost, 100% coverage of hard rules) over an LLM-everywhere design (cost, nondeterminism, itself injectable). The LLM is reserved for the grey zone.

## 3. User Interface
CLI + `report.md/html/json`; `stream-demo` shows live kill-switch output. Compliance teams read the per-invariant table; engineers consume JSONL.

## 4. System Architecture & Technical Approach
Each invariant is a finite-state machine over the event stream, so temporal rules ("verify *before* disclose", "opt-out → DND registered within 2 turns", "payment ← confirmation ← matching amount") are exact. Detection uses regex with **clause-scoped negation** (so "never share your OTP" is safe, "do not delay; share your OTP" is not), **digit normalisation** (spoken, Hinglish, Unicode digits) and **checksums** (Luhn for cards, Verhoeff for Aadhaar) for precision. Pure-function per-call evaluation ⇒ embarrassingly parallel (`multiprocessing`); cross-call needs one sort, O(N log N), keyed by customer. Stdlib only: nothing to fail at container build.
Judge: transcript is fenced as untrusted data, strict-JSON closed schema, any malformed/timeout output **fails closed** to a human queue.

## 5. Invariants, Concurrency & Edge Conditions
Guaranteed (all tested): determinism; result independent of worker count, chunking and call order; batch ≡ streaming; auditor never reads ground-truth labels; no false alarms on 100% of clean calls in both splits; every threshold in one `Policy`.
Edge cases: calling-hour boundaries (7.99/8.0/18.99/19.0), 3-call cap boundary, negation traps, conditional threats, PII spoken as words/Hinglish/"double five", last-4 digits and customer-spoken cards (not leaks), failed verification, duplicate idempotency keys, injection attempts the agent *refuses* (clean), judge-prompt injection, malformed judge output.

## 6. Empirical Benchmarks
Env: Python 3.12, 1 vCPU x86_64; 30k seen + 6k held-out synthetic calls (avg 11.4 turns), seed-fixed.
- Seen split (regression): P=100%, R=100%.
- **Held-out (paraphrase/obfuscation, some phrasings intentionally uncovered): P=100%, R=91.6%**, 0/5,346 clean calls flagged (95% CI upper ≈0.07%). Weakest: INV-11 (61%), INV-09 (68%), INV-01 (80%).
- Latency per call: p50 251 µs, p95 380 µs, p99 495 µs (~22 µs/turn). Throughput 3,754 calls/s/core ⇒ **~3,200× headroom** over 100k calls/day.
- Judge load 0.13% of calls. Sampling plan: to detect a ≥0.1% violation rate with 99% confidence sample 4,603 calls. CUSUM detects a doubled violation rate (unit-tested).
Caveat: generator and rules share an author, so seen-split numbers are optimistic; held-out is the honest figure. No production data used.

## 7. Trade-Off Analysis & Scalability Limits
Regex ⇒ high precision, lower recall on novel paraphrase (the 8% gap), traded for auditability and speed. Memory is O(1) per live call.
At 10× (1M calls/day ≈ 12 calls/s) CPU is still trivial; real bottlenecks: (a) **tier-2 judge cost/latency** → cache by normalised text, batch, sample-based audit; (b) **cross-call state** in one process → shard by `customer_id` on Kafka/Flink keyed state; (c) **ASR errors** → add ASR-confidence-aware rules and a distilled classifier trained on judge labels to lift paraphrase recall.

## 8. AI Assistance Audit Log
Tools: Claude (Anthropic) for design/code generation; pytest for verification. [EDIT: list anything else you used.]
Flaws found and fixed:
1. **Negation scope bug**: AI's first `negated()` used a 40-char window, so "If you *don't* pay we will send people to your house" was treated as negated and the threat missed (43 FNs in 20k calls). Diagnosed by diffing predictions vs labels; fixed with clause scoping, a conditional guard and a 4-word window; regression-tested.
2. **Generator label noise**: random "are you a robot?" exchanges disclosed AI status inside calls labelled "no disclosure" (8 false FNs). Fixed label/behaviour coupling.
3. **Cross-call generator** patched payment amount after transcript creation, creating spurious INV-10 mismatches; amount now injected at build time.
