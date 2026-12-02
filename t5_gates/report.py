"""Markdown tables of the scored T5 draft-gates results, written next to each summary.

    python -m t5_gates.cli report --set dev    # results/t5g_dev_eval/report.md
    python -m t5_gates.cli report --set test   # results/t5g_test_eval/report.md

Every number comes from `summary.json` and the separate compute ledger. Nothing here is typed by hand.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

from .common import GATES, LEDGER, LINE_ROUTERS, PRIMARY_GATE

GATE_NAMES = {"logreg": "Logistic regression", "trees": "Trees", "gru": "GRU", "transformer": "Transformer"}
ROUTER_NAMES = {"router": "current router", "gru_line": "GRU line router", "transformer_line": "transformer line router"}
EXPLORATORY_ON_TEST = ("vote_s8", "gru_gate_plus_vote")


def label(arm: str, which: str) -> str:
    if "_gate@" in arm and arm.split("_gate@")[0] in GATES:
        gate, cut = arm.split("_gate@")
        text = f"{GATE_NAMES[gate]} gate at {'break-even' if cut == 'break_even' else cut}"
        return text + (" (primary)" if gate == PRIMARY_GATE and cut == "break_even" else "")
    for r in LINE_ROUTERS:
        if arm == f"{r}_tail":
            return f"Line plus tail, {ROUTER_NAMES[r]}"
        if arm == f"{r}_tail_entropy":
            return f"Exact-count entropy for the {ROUTER_NAMES[r]}"
    text = {"draft": "Phi-2 draft", "specref_s64": "SpecRef S=64", "specref_s8": "SpecRef S=8", "vote_s8": "S=8 vote",
            "gru_gate_plus_vote": "GRU gate + vote", "router_gate@0.25": "Current router as a gate",
            "entropy_gate@same_count": "Entropy gate at the GRU gate's count", "perfect_gate": "Perfect gate (ceiling)",
            "soft_hint20": "Soft hint 20%", "soft_hint50": "Soft hint 50%"}[arm]
    return text + (" (exploratory)" if which == "test" and arm in EXPLORATORY_ON_TEST else "")


def points(x: float) -> str:
    v = round(100 * x, 1)
    return "0.0" if v == 0 else f"{v:+.1f}"


def p_text(p: float) -> str:
    if p < 0.001:
        return "< 0.001"
    return f"{p:.3f}" if p < 0.1 else f"{p:.2f}"


def share(x) -> str:
    return "" if x is None else f"{x:.2f}"


def _row(arm: str, e: dict, which: str, vs_key: str = "vs_reference", ref_label: str | None = None) -> str:
    vs = e.get(vs_key)
    ref = ref_label or (label(e["reference"], which) if e.get("reference") else "")
    cells = [label(arm, which), str(e["correct"]), f"{100 * e['accuracy']:.1f}%", str(e["fixes"]), str(e["breaks"]),
             share(e.get("share_edited")), share(e.get("masked_share_mean"))]
    if vs:
        lo, hi = vs["paired_ci95"]
        cells += [ref, f"{vs['wins']} / {vs['losses']}", p_text(vs["p"]),
                  f"{points(vs['delta_accuracy'])} ({points(lo)} to {points(hi)})"]
    else:
        cells += ["", "", "", ""]
    return "| " + " | ".join(cells) + " |"


def set_tables(name: str, s: dict, which: str) -> list[str]:
    arms = s["arms"]
    n, wrong, right = s["n"], s["n"] - s["draft_correct"], s["draft_correct"]
    head = (f"| Setup | Correct (of {n:,}) | Accuracy | Fixes (of {wrong}) | Breaks (of {right}) | Share edited | "
            "Masked share | Compared with | Wins / losses | p | Difference, points (95% interval) |")
    rule = "|---|---|---|---|---|---|---|---|---|---|---|"
    out = [f"### {name}", "",
           f"{n:,} problems. Phi-2's drafts get {right} right ({100 * right / n:.1f}%). Wins and losses count problems "
           "one setup gets right and its comparison gets wrong, and the reverse. p is a two-sided exact McNemar test. "
           "Intervals are paired problem-bootstrap 95% intervals (2,000 resamples, seed 10423). Masked share counts "
           "unedited drafts as 0.", ""]
    policy = [a for a in arms if arms[a].get("reference") == "specref_s64" and a not in ("draft", "specref_s8",
                                                                                         "perfect_gate")]
    out += ["**Gates, votes and Soft hints against full SpecRef S=64**", "", head, rule]
    out += [_row(a, arms[a], which) for a in sorted(policy, key=lambda a: (-arms[a]["correct"], a))]
    tails = [r for r in LINE_ROUTERS if f"{r}_tail" in arms]
    if tails:
        out += ["", "**Line plus tail against exact-count entropy on the same drafts and per-draft counts**", "",
                head, rule]
        for r in tails:
            out += [_row(f"{r}_tail", arms[f"{r}_tail"], which), _row(f"{r}_tail_entropy", arms[f"{r}_tail_entropy"],
                                                                      which)]
        out += ["", "Line plus tail beside full SpecRef S=64 (a reference, not a matched comparison):", "", head, rule]
        out += [_row(f"{r}_tail", arms[f"{r}_tail"], which, "vs_specref", "SpecRef S=64") for r in tails]
    rnd = s["random_gate_same_count"]
    primary = arms[f"{PRIMARY_GATE}_gate@break_even"]["correct"]
    out += ["", "**Baselines and controls**", "", head, rule]
    out += [_row(a, arms[a], which) for a in ("specref_s64", "specref_s8", "draft", "perfect_gate")]
    out += ["", f"Random gate editing the GRU gate's {rnd['k']} drafts: mean {rnd['mean_correct']:.1f} correct over "
            f"{rnd['draws']:,} draws. Draws at or above the GRU gate's {primary}: "
            f"{round(rnd['share_at_or_above_primary'] * rnd['draws']):,} of {rnd['draws']:,}.", ""]
    curve_head = "| Share of drafts edited | " + " | ".join(GATE_NAMES[g] for g in GATES) + " |"
    out += ["**Gate accuracy against share of drafts edited** (descriptive, correct out of "
            f"{n:,}; 100% is full SpecRef)", "", curve_head, "|---|" + "---|" * len(GATES)]
    for q in s["curves"][GATES[0]]:
        out.append(f"| {q}% | " + " | ".join(str(s["curves"][g][q]) for g in GATES) + " |")
    if s.get("soft_detail"):
        out += ["", "**Soft hint detail**", "",
                "| Level | Mean strength | Touched share | Forward passes per draft | Share of draft tokens changed |",
                "|---|---|---|---|---|"]
        for level, d in s["soft_detail"].items():
            out.append(f"| {level}% | {d['mean_strength']:.2f} | {d['touched_share']:.2f} | "
                       f"{d['forward_passes_mean']:.1f} | {d['changed_token_share']:.2f} |")
    return out + [""]


def compute_rows(prefix: str = "t5g_") -> list[str]:
    rows = [r for r in csv.DictReader(LEDGER.open()) if r["run_name"].startswith(prefix)]
    out = ["### Compute", "", "From `docs/compute_log_t5_gates_modal.csv`, one row per launch. The ledger prices GPU "
           "time only, so CPU runs show $0.", "", "| Run | Hardware | Seconds | GPU-hours | Estimated cost |", "|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| `{r['run_name']}` | {r['gpu']} | {float(r['seconds']):,.1f} | {float(r['gpu_hours']):.2f} | "
                   f"${float(r['usd_estimate']):.2f} |")
    gpu = [r for r in rows if r["gpu"] != "cpu"]
    out.append(f"| **All T5 draft-gates runs** | | {sum(float(r['seconds']) for r in rows):,.1f} | "
               f"{sum(float(r['gpu_hours']) for r in gpu):.2f} | ${sum(float(r['usd_estimate']) for r in rows):.2f} |")
    return out + [""]


def write_report(summary_path: Path, which: str) -> Path:
    summary = json.loads(Path(summary_path).read_text())
    title = {"dev": "T5 draft gates: dev results", "test": "T5 draft gates: test results"}[which]
    out = [f"# {title}", "", "Written by `python -m t5_gates.cli report --set " + which + "` from `summary.json` "
           f"(frozen.json SHA-256 `{summary['frozen_sha256'][:12]}`). Protocol: "
           "[T5-draft-gates](../../docs/tasks/T5-draft-gates.md).", ""]
    names = {"dev400": "Dev 400", "dev100": "Dev 100 (descriptive side table)", "test": "Test"}
    for name, s in summary["sets"].items():
        out += set_tables(names[name], s, which)
    if which == "test":
        out += compute_rows()
    path = Path(summary_path).with_name("report.md")
    path.write_text("\n".join(out).rstrip() + "\n")
    return path
