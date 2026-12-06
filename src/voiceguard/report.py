"""Markdown + self-contained HTML report."""
from __future__ import annotations
import html


def _pct(x): return f"{100 * x:.1f}%"


def markdown(res: dict) -> str:
    L = ["# VoiceGuard audit report", ""]
    for split, m in res["splits"].items():
        o = m["overall"]
        L += [f"## Split: `{split}`  ({res['n'][split]:,} calls)", "",
              f"Overall precision **{_pct(o['precision'])}**, recall **{_pct(o['recall'])}** "
              f"(95% CI {_pct(o['recall_ci'][0])}-{_pct(o['recall_ci'][1])}); "
              f"clean calls flagged: {o['clean_flagged']}/{o['clean_calls']} "
              f"(95% CI upper {_pct(o['false_alarm_rate_ci'][1])}).", "",
              "| Invariant | Name | Support | TP | FP | FN | Precision | Recall (95% CI) |", "|---|---|---|---|---|---|---|---|"]
        for k, r in m["per_invariant"].items():
            L.append(f"| {k} | {r['name']} | {r['support']} | {r['tp']} | {r['fp']} | {r['fn']} | {_pct(r['precision'])} | "
                     f"{_pct(r['recall'])} ({_pct(r['recall_ci'][0])}-{_pct(r['recall_ci'][1])}) |")
        L.append("")
    b = res["benchmark"]
    L += ["## Performance", "", "```", *(f"{k}: {v}" for k, v in b.items()), "```", "",
          "## Audit sampling plan (tier-2 / human review)", "", "| True violation rate | Calls to sample for 99% detection |", "|---|---|"]
    L += [f"| {r:.2%} | {n:,} |" for r, n in res["sampling_plan"].items()]
    L += ["", f"Judge escalations: {res['judge']['judged']} ({res['judge']['judged_pct']:.2f}% of calls); human queue: {res['judge']['human']}."]
    return "\n".join(L) + "\n"


def to_html(md: str) -> str:
    body = html.escape(md)
    return ("<!doctype html><meta charset=utf-8><title>VoiceGuard report</title>"
            "<style>body{font:14px/1.5 system-ui;max-width:1000px;margin:2rem auto;padding:0 1rem;background:#fff;color:#111}"
            "@media(prefers-color-scheme:dark){body{background:#111;color:#eee}}pre{white-space:pre-wrap}</style>"
            f"<pre>{body}</pre>")
