"""Report figures drawn from results/ (scripts/make_figures.py writes them to reports/<report>/figures/).

Each function takes the rows from results_index.load_runs and writes one PDF. A figure with no
matching runs is still drawn with its axes, planned budgets, and legend, so it works as a skeleton
plot until the runs land. Only runs with `final: true` are used, the same rule as the tables.

Colors follow a fixed categorical order (one hue per masking rule, never reassigned), and every
series also has its own marker shape, so no reading depends on color alone.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from .final_tables import FOLLOWUP_ROUTERS  # noqa: E402
from .results_index import load_outcomes  # noqa: E402
from .tables import MASK_RULES, MASK_SHARES, NONMATH_SHARES, pick  # noqa: E402

# Fixed categorical order, one slot per rule. Validated palette (light surface).
RULE_COLOR = {"topk": "#2a78d6", "graded": "#eb6834", "thresh": "#1baf7a", "soft": "#eda100", "random": "#e87ba4"}
RULE_DODGE = {"topk": -0.02, "thresh": -0.01, "graded": 0.0, "soft": 0.01, "random": 0.02}  # x offset so rules at one budget don't overlap
RULE_MARKER = {"topk": "o", "graded": "s", "thresh": "^", "soft": "D", "random": "v"}
FIX_COLOR, BREAK_COLOR = "#2a78d6", "#eb6834"
INK, INK_2, INK_3, GRID = "#0b0b0b", "#52514e", "#8a8984", "#e4e3df"

COLUMN_IN, PAGE_IN = 3.25, 6.75  # course template: one column and full text width, in inches

STYLE = {
    "font.family": "serif", "font.serif": ["Times New Roman", "Times", "Nimbus Roman", "DejaVu Serif"],
    "font.size": 8, "axes.titlesize": 8, "axes.labelsize": 8, "xtick.labelsize": 7, "ytick.labelsize": 7,
    "legend.fontsize": 7, "axes.edgecolor": INK_3, "axes.labelcolor": INK, "xtick.color": INK_2,
    "ytick.color": INK_2, "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": 0.6,
    "xtick.major.width": 0.6, "ytick.major.width": 0.6, "pdf.fonttype": 42,
}


def _save(fig, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    # No creation date, so rerunning on the same results gives the same file.
    fig.savefig(path, bbox_inches="tight", pad_inches=0.02, metadata={"CreationDate": None})
    plt.close(fig)
    return path


def _counts(row: dict) -> tuple[float, float, int, int]:
    """Fixed and broken drafts (seed-averaged) and the number of wrong and right drafts, from outcomes.csv."""
    outcomes = load_outcomes(row)
    if outcomes is None:
        n = row["n"]
        wrong, right = round(n * (1 - row["a0"])), round(n * row["a0"])
        return row["fix_rate"] * wrong, row["break_rate"] * right, wrong, right
    pairs = list(outcomes.values())
    fixed = sum(a for b, a in pairs if b == 0)
    broken = sum(1 - a for b, a in pairs if b == 1)
    return fixed, broken, sum(b == 0 for b, _ in pairs), sum(b == 1 for b, _ in pairs)


def fix_break_test(rows: list[dict], path: Path) -> Path:
    """RQ1: drafts SpecRef fixed (right of zero) and broke (left of zero) on GSM8K test, at S = 64 and S = 8."""
    final = [r for r in rows if r["final"] and r["split"] == "test" and r["rule"] == "topk"
             and r["specref_expand"] and r["math_chars"] == "strict" and r["choose_from"] == "all"]
    runs = [(f"SpecRef, $S = {s}$", pick(final, f"SpecRef S = {s} on test", lambda r, s=s: r["steps"] == s))
            for s in (64, 8)]
    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(COLUMN_IN, 1.35))
        span, labels = 1.0, []
        for y, (label, r) in enumerate(runs):
            if r is None:
                ax.text(0, y, "planned", ha="center", va="center", color=INK_3, fontsize=7)
                labels.append(label)
                continue
            fixed, broken, _, _ = _counts(r)
            span = max(span, fixed, broken)
            labels.append(f"{label}\nnet {fixed - broken:+.0f}")
            ax.barh(y, fixed, height=0.5, color=FIX_COLOR, edgecolor="white", linewidth=1)
            ax.barh(y, -broken, height=0.5, color=BREAK_COLOR, edgecolor="white", linewidth=1)
            ax.text(fixed, y, f" {fixed:.0f}", va="center", ha="left", color=INK, fontsize=7)
            ax.text(-broken, y, f"{broken:.0f} ", va="center", ha="right", color=INK, fontsize=7)
        ax.set_yticks(range(len(runs)), labels)
        ax.set_ylim(len(runs) - 0.5, -0.5)
        ax.set_xlim(-span * 1.25, span * 1.25)
        ax.axvline(0, color=INK_3, linewidth=0.6)
        ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{abs(v):.0f}"))
        ax.set_xlabel("Correct drafts broken  |  wrong drafts fixed")
        ax.spines["left"].set_visible(False)
        ax.tick_params(axis="y", length=0)
        ax.legend(handles=[matplotlib.patches.Patch(color=FIX_COLOR, label="fixed"),
                           matplotlib.patches.Patch(color=BREAK_COLOR, label="broken")],
                  loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, frameon=False, handlelength=1)
        return _save(fig, path)


ARENAS = [
    ("Selective math ($\\rho$ over all tokens)", lambda r: not r["specref_expand"] and r["choose_from"] == "all",
     "masked_share", [s for s, _ in MASK_SHARES if s != "specref"], "Masked share $\\rho$"),
    ("All math hidden ($\\rho_{\\mathrm{free}}$ over non-math tokens)",
     lambda r: r["specref_expand"] and r["choose_from"] == "non_math",
     "free_masked_share", [s for s, _ in NONMATH_SHARES if s != "specref"], "Share of non-math tokens hidden"),
]


def _specref_point(rows: list[dict], split: str) -> dict | None:
    return pick([r for r in rows if r["final"] and r["split"] == split and r["rq"] == "RQ3"
                 and r["target_share"] is None],
                f"full SpecRef on {split}",
                lambda r: r["choose_from"] == "all" and r["rule"] == "topk" and r["specref_expand"]
                and r["math_chars"] == "strict")


def fb_vs_budget(rows: list[dict], split: str, path: Path, specref_free_share: float | None = None,
                 titles: list[tuple[str, str]] | None = None, *, compact: bool = False) -> Path:
    """RQ2: fix rate F and break rate B against the masked share, one line per rule, one column per arena.

    Each point sits at the run's realized share, nudged left or right by rule so points at one budget don't
    overlap, with its 95% interval. Faint vertical lines mark the
    planned budgets. Full SpecRef is drawn as a star where its realized share falls on that axis. Its run
    doesn't record a share of the non-math tokens, so the caller passes it (SpecRef's share of the tokens
    the fixed rules leave visible, from scripts/mask_shares.py on the same problems).
    """
    final = [r for r in rows if r["final"] and r["split"] == split and r["score"] == "entropy"
             and r["target_share"] is not None and r["rule"] in RULE_COLOR]
    spec = _specref_point(rows, split)
    metrics = [("fix_rate", "f_lo", "f_hi", "Fix rate $F$ (%)"), ("break_rate", "b_lo", "b_hi", "Break rate $B$ (%)")]
    with plt.rc_context(STYLE):
        fig, axes = plt.subplots(2, 2, figsize=(PAGE_IN, 2.45 if compact else 3.3),
                                 sharex="col", sharey="row" if compact else False)
        arenas = ARENAS if titles is None else [(t, f, k, p, x) for (_, f, k, p, _), (t, x) in zip(ARENAS, titles)]
        for col, (title, in_arena, share_key, planned, xlabel) in enumerate(arenas):
            arena = [r for r in final if in_arena(r) and r[share_key] is not None]
            for row_i, (key, lo, hi, ylabel) in enumerate(metrics):
                ax = axes[row_i][col]
                for s in planned:
                    ax.axvline(s, color=GRID, linewidth=0.8, zorder=0)
                plotted = False
                for label, rule in MASK_RULES:
                    pts = sorted((r[share_key], r[key], r[lo], r[hi]) for r in arena
                                 if r["rule"] == rule and r[key] is not None)
                    if not pts:
                        continue
                    xs, ys = [p[0] + RULE_DODGE[rule] for p in pts], [100 * p[1] for p in pts]
                    err = [[100 * (p[1] - p[2]) if p[2] is not None else 0 for p in pts],
                           [100 * (p[3] - p[1]) if p[3] is not None else 0 for p in pts]]
                    ax.errorbar(xs, ys, yerr=err, color=RULE_COLOR[rule], marker=RULE_MARKER[rule], markersize=4,
                                linewidth=1.2, elinewidth=0.6, capsize=0, markeredgecolor="white",
                                markeredgewidth=0.6, label=label)
                    plotted = True
                spec_x = None if spec is None else (spec["masked_share"] if col == 0 else specref_free_share)
                if spec is not None and spec_x is not None and spec[key] is not None:
                    point = 100 * spec[key]
                    if compact and spec[lo] is not None and spec[hi] is not None:
                        ax.errorbar([spec_x], [point], yerr=[[point - 100 * spec[lo]], [100 * spec[hi] - point]],
                                    fmt="none", ecolor=INK, elinewidth=0.7)
                    ax.plot([spec_x], [point], marker="*", markersize=8, color=INK, linestyle="none",
                            markeredgecolor="white", markeredgewidth=0.5, label="Full SpecRef")
                    plotted = True
                ax.set_xlim(0, 1)
                if not compact:
                    ax.set_ylim(0, None if plotted else 50)
                if not compact or col == 0:
                    ax.set_ylabel(ylabel)
                ax.grid(axis="y", color=GRID, linewidth=0.5)
                ax.set_axisbelow(True)
                if row_i == 0:
                    ax.set_title(title, color=INK)
                else:
                    ax.set_xlabel(xlabel)
                if not plotted:
                    ax.text(0.5, 0.5, "planned", transform=ax.transAxes, ha="center", va="center",
                            color=INK_3, fontsize=7)
        handles = [matplotlib.lines.Line2D([], [], color=RULE_COLOR[rule], marker=RULE_MARKER[rule], markersize=4,
                                           linewidth=1.2, label=label) for label, rule in MASK_RULES]
        handles.append(matplotlib.lines.Line2D([], [], color=INK, marker="*", markersize=8, linestyle="none",
                                               label="Full SpecRef"))
        legend_y = 0.99 if compact else 1.0
        fig.legend(handles=handles, loc="upper center" if compact else "lower center",
                   bbox_to_anchor=(0.5, legend_y), ncol=len(handles), frameon=False)
        if compact:
            # Set the shared limits after all panels have contributed their interval extents.
            for left, _ in axes:
                left.set_ylim(bottom=-1)
            fig.subplots_adjust(left=0.08, right=0.975, top=0.79, bottom=0.17, hspace=0.16, wspace=0.09)
        else:
            fig.tight_layout(h_pad=0.6, w_pad=1.5)
        return _save(fig, path)


CODE_SUITE_STYLE = {  # one hue and marker per suite, the same in both panels
    ("humaneval", "base"): ("HumanEval", "#2a78d6", "o"),
    ("humaneval", "plus"): ("HumanEval+", "#1baf7a", "s"),
    ("mbpp", "base"): ("MBPP", "#eb6834", "^"),
    ("mbpp", "plus"): ("MBPP+", "#8a5cc2", "D"),
}
CODE_POLICY_LABELS = (("specref_tail_off", "SpecRef, tail off"), ("topk", "TopK"), ("thresh", "Thresh"),
                      ("graded", "Graded"), ("soft", "Soft"), ("random", "Random"))
CODE_TARGET_LABELS = (("specref", "Full SpecRef count"), ("topk", "Selective TopK count"))


def _code_points(ax, labels, series, offsets):
    for (suite, points), dy in zip(series, offsets):
        name, color, marker = CODE_SUITE_STYLE[suite]
        for y, entry in enumerate(points):
            change, (low, high) = 100 * entry["delta"], (100 * v for v in entry["ci95"])
            ax.errorbar(change, y + dy, xerr=[[change - low], [high - change]], fmt=marker, color=color,
                        markersize=3.5, elinewidth=0.8, capsize=2, label=name if y == 0 else None)
    ax.set_yticks(range(len(labels)), labels)
    ax.set_ylim(len(labels) - 0.5, -0.5)
    ax.axvline(0, color=INK_3, linewidth=0.7)
    ax.grid(axis="x", color=GRID, linewidth=0.55)
    ax.set_axisbelow(True)


def code_breaks(masking: dict | None, statement: dict | None, path: Path, stacked: bool = False,
                *, report_layout: bool = False) -> Path:
    """Break-rate differences on held-out code with paired 95% intervals.

    Left: T3-C complete policies minus full SpecRef, each at its own budget. Right: T3-D statement masks
    minus token-level entropy at exactly the same count on every draft. Pass None for a study that is not
    approved for manuscript use, and its panel stays empty with a note."""
    with plt.rc_context(STYLE):
        if stacked:  # one column of the report: complete policies on top, exact-count pairs below
            fig, (left, right) = plt.subplots(2, 1, figsize=(COLUMN_IN, 2.85), height_ratios=(2.1, 1))
        elif report_layout:
            fig, (left, right) = plt.subplots(1, 2, figsize=(PAGE_IN, 2.1), width_ratios=(1.15, 1))
        else:
            fig, (left, right) = plt.subplots(1, 2, figsize=(PAGE_IN, 2.6), width_ratios=(1.35, 1))
        left.set_title("Complete policies minus full SpecRef\n(each policy at its own budget)", loc="left")
        right.set_title("Statement minus entropy\n(same count on every draft)", loc="left")
        if report_layout:
            left.set_title("Complete policy vs full SpecRef", loc="left")
            right.set_title("Statement vs equal-count entropy", loc="left")
            fig.supxlabel("Break-rate difference (percentage points)", y=0.15, fontsize=8)
        else:
            for ax in (left, right):
                ax.set_xlabel("Change in break rate (percentage points)")
        if masking is None:
            left.text(0.5, 0.5, "Pending team approval", ha="center", va="center", transform=left.transAxes, color=INK_2)
            left.set_yticks([])
        else:
            suites = [(key, [masking["benchmarks"][key[0]][key[1]]["comparisons"][f"{p}_vs_specref"]
                             ["paired_differences"]["break_rate"] for p, _ in CODE_POLICY_LABELS])
                      for key in CODE_SUITE_STYLE]
            _code_points(left, [label for _, label in CODE_POLICY_LABELS], suites, (-0.27, -0.09, 0.09, 0.27))
        if statement is None:
            right.text(0.5, 0.5, "Pending team approval", ha="center", va="center", transform=right.transAxes, color=INK_2)
            right.set_yticks([])
        else:
            suites = [(("mbpp", suite), [statement["suites"][suite][t]["paired_statement_minus_entropy"]["break_rate"]
                                         for t, _ in CODE_TARGET_LABELS]) for suite in ("base", "plus")]
            _code_points(right, [label for _, label in CODE_TARGET_LABELS], suites, (-0.12, 0.12))
        handles = {}
        for ax in (left, right):
            for handle, label in zip(*ax.get_legend_handles_labels()):
                handles.setdefault(label, handle)
        if handles:
            fig.legend(handles.values(), handles.keys(), frameon=False, ncol=4 if not stacked else 2,
                       loc="lower center", bbox_to_anchor=(0.5, 0 if report_layout else (-0.04 if stacked else -0.08)))
        fig.tight_layout(rect=(0, 0.20 if report_layout else (0.07 if stacked else 0.06), 1, 1))
        return _save(fig, path)


HELDOUT_COMPARISONS = (  # (paired key, label, what the comparison holds fixed)
    ("judge_tail__vs__judge_tail_entropy", "GUIDE vs entropy", "same drafts, same token count"),
    ("judge_gated_specref__vs__specref", "Judge-gated SpecRef vs SpecRef", "same edits, judge decides whether"),
    ("judge_tail__vs__judge_gated_specref", "GUIDE vs judge-gated SpecRef", "same edited drafts, different masks"),
    ("judge_tail__vs__specref", "GUIDE vs SpecRef", "complete policies, own budgets"),
    ("judge_tail__vs__fixed_suffix", "GUIDE vs finder-free suffix", "complete policies, own budgets"),
)
HELDOUT_POLICIES = (("judge_tail", "GUIDE"), ("judge_gated_specref", "Judge-gated SpecRef"),
                    ("specref", "Full SpecRef"), ("fixed_suffix", "Finder-free suffix"),
                    ("judge_tail_entropy", "Entropy, same count"), ("no_edit", "Unedited draft"))


def gru_gate_sweep(test: dict, path: Path) -> Path:
    """Plot the saved test sweep and mark the operating point chosen on training drafts."""
    sweep = sorted((int(share), 100 * correct / test["n"]) for share, correct in test["curves"]["gru"].items())
    shares, accuracies = zip(*sweep, strict=True)
    gate = test["arms"]["gru_gate@break_even"]
    baseline = test["arms"]["specref_s64"]

    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(4.45, 2.15))
        ax.plot(shares, accuracies, "o-", color=FIX_COLOR, markersize=3.7, linewidth=1,
                label="Held-out sweep")
        ax.axhline(100 * baseline["accuracy"], color=INK_3, linestyle="--", linewidth=1,
                   label="Full SpecRef")
        ax.scatter(100 * gate["share_edited"], 100 * gate["accuracy"], marker="D", color=INK,
                   s=32, zorder=4, label="Training-derived cutoff")
        ax.set(xlabel="Drafts selected for editing (%)", ylabel="Final-answer accuracy (%)",
               xlim=(7, 103), xticks=(10, 25, 50, 75, 100))
        ax.grid(axis="y", color=GRID, linewidth=0.55)
        ax.set_axisbelow(True)
        ax.legend(loc="lower right", frameon=False)
        fig.tight_layout()
        return _save(fig, path)


def heldout(metrics: dict, path: Path, followup: dict | None = None) -> Path:
    """Held-out GSM8K test: paired accuracy differences (left) and fix and break rates by policy (right)."""
    primary, judge_gate, *complete = [
        (metrics["paired"][key], f"{label}\n{held}", marker)
        for (key, label, held), marker in zip(
            HELDOUT_COMPARISONS, ("s", "^" if followup else "o", "o", "o", "o"), strict=True
        )
    ]
    comparisons = [primary, judge_gate, *complete]
    arms = dict(metrics["arms"])
    policies = list(HELDOUT_POLICIES)
    if followup:
        gate = "gru_gate@break_even"
        placement = [(followup[key]["vs_reference"], f"{label} vs entropy\nsame count per draft", "D")
                     for key, label in FOLLOWUP_ROUTERS]
        learned_gate = (followup[gate]["vs_reference"], "GRU-gated SpecRef vs SpecRef\nsame edits, GRU selects", "^")
        comparisons = [primary, *placement, judge_gate, learned_gate, *complete]
        arms[gate] = followup[gate]
        policies.insert(2, (gate, "GRU-gated SpecRef"))
    with plt.rc_context(STYLE):
        fig, (left, right) = plt.subplots(1, 2, figsize=(PAGE_IN, 3.5 if followup else 2.6),
                                          width_ratios=(1.18, 1))
        labels = []
        for y, (entry, label, marker) in enumerate(comparisons):
            change, (low, high) = 100 * entry["delta_accuracy"], (100 * v for v in entry["paired_ci95"])
            primary = y == 0
            color = {"s": INK, "D": "#336651", "^": "#713c81", "o": FIX_COLOR}[marker]
            left.errorbar(change, y, xerr=[[change - low], [high - change]], fmt=marker,
                          color=color, markersize=6 if primary else 4.5,
                          elinewidth=1.4 if primary else 0.9, capsize=2.5)
            left.annotate(f"{change:+.1f}", (high, y), xytext=(4, 0), textcoords="offset points", va="center",
                          fontsize=7, color=INK_2)
            labels.append(label)
        left.set_yticks(range(len(labels)), labels)
        left.set_ylim(len(labels) - 0.5, -0.5)
        left.axvline(0, color=INK_3, linewidth=0.8)
        left.set_xlim(-2.2 if followup else -1, 15)
        left.set_xlabel("Accuracy difference (percentage points)")
        left.set_title("Paired accuracy differences", loc="left", fontweight="bold")
        left.grid(axis="x", color=GRID, linewidth=0.55)
        left.set_axisbelow(True)
        ys = range(len(policies))
        fix = [100 * arms[k]["fixes"] / arms[k]["initially_wrong"] for k, _ in policies]
        brk = [100 * arms[k]["breaks"] / arms[k]["initially_right"] for k, _ in policies]
        bars_f = right.barh([y - 0.19 for y in ys], fix, 0.36, color=FIX_COLOR, label="Fixed")
        bars_b = right.barh([y + 0.19 for y in ys], brk, 0.36, color=BREAK_COLOR, hatch="////", edgecolor="white",
                            linewidth=0, label="Broken")
        for bars, key in ((bars_f, "fixes"), (bars_b, "breaks")):
            for bar, (k, _) in zip(bars, policies):
                right.annotate(str(arms[k][key]), (bar.get_width(), bar.get_y() + bar.get_height() / 2),
                               xytext=(3, 0), textcoords="offset points", va="center", fontsize=7.2, color=INK_2)
        right.set_yticks(list(ys), [name for _, name in policies])
        right.set_ylim(len(policies) - 0.5, -0.5)
        right.set_xlim(0, 50)
        right.set_xticks([0, 10, 20, 30])
        right.set_xlabel("Fix and break rate (%)")
        right.set_title("Outcomes by policy", loc="left", fontweight="bold")
        right.text(49.5, 1.015, "Accuracy", transform=right.get_xaxis_transform(),
                   ha="right", va="bottom", fontsize=7)
        for y, (key, _) in enumerate(policies):
            right.text(49.5, y, f"{100 * arms[key]['accuracy']:.1f}%", ha="right", va="center",
                       fontsize=8, fontweight="bold" if y == 0 else "normal")
        right.grid(axis="x", color=GRID, linewidth=0.55)
        right.set_axisbelow(True)
        right.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.15 if followup else -0.23), ncol=2,
                     handlelength=1, columnspacing=1, fontsize=7)
        fig.tight_layout()
        return _save(fig, path)
