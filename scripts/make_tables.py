"""Write report tables from results/ and docs/compute_log.csv.

    python scripts/make_tables.py            # write the .tex files
    python scripts/make_tables.py --check    # exit 1 if any table is out of date (CI)
    python scripts/make_tables.py --report final

Only runs with `final: true` in their config are used. Commit the tables and push to main:
the Overleaf sync then copies them into the Overleaf project, where the report includes them
with \\input{tables/<name>}. Never edit these files by hand, in the repo or in Overleaf.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from guide import final_tables, tables  # noqa: E402
from guide.results_index import load_runs  # noqa: E402


def build() -> dict[str, str]:
    return build_midway(*experiment_inputs())


def experiment_inputs() -> tuple[list[dict], dict]:
    rows = load_runs(ROOT / "results", ROOT / "docs" / "compute_log.csv")
    ref = yaml.safe_load((ROOT / "docs" / "reference_results.yaml").read_text())
    return rows, ref


def build_midway(rows: list[dict], ref: dict) -> dict[str, str]:
    log = ROOT / "docs" / "compute_log.csv"
    return {
        "replication.tex": tables.replication(rows, ref),
        "masking_test.tex": tables.masking(rows, "test"),
        "masking_dev.tex": tables.masking(rows, "dev"),
        "masking_nonmath_test.tex": tables.masking_nonmath(rows, "test"),
        "masking_nonmath_dev.tex": tables.masking_nonmath(rows, "dev"),
        "specref_decomposition_test.tex": tables.decomposition(rows, "test"),
        "specref_decomposition_dev.tex": tables.decomposition(rows, "dev"),
        "mask_shares.tex": tables.mask_shares(ROOT / "results"),
        "rq2_paired_dev.tex": tables.rq2_paired(rows, "dev"),
        "rq2_paired_test.tex": tables.rq2_paired(rows, "test"),
        "placement_confirmation.tex": tables.placement_confirmation(ROOT / "results"),
        "code_control.tex": tables.code_control(ROOT / "results"),
        "compute.tex": tables.compute(log, yaml.safe_load((ROOT / "configs" / "compute_prices.yaml").read_text())),
        "soft_touched.tex": tables.soft_touched(ROOT / "results"),
        "compute_projection.tex": tables.compute_projection(
            log, yaml.safe_load((ROOT / "configs" / "compute_projection.yaml").read_text()),
            yaml.safe_load((ROOT / "configs" / "compute_prices.yaml").read_text())),
    }


# The final report counts every ledger. The separate Modal workspace keeps its own ledgers and billing limit.
LEDGERS = (
    ("Main", "compute_log.csv"),
    ("Code policies", "compute_log_t3c_modal.csv"),
    ("Statement masks", "compute_log_t3d_modal.csv"),
    ("Learned refinement", "compute_log_t5_gates_modal.csv"),
)


def build_final() -> dict[str, str]:
    rows, ref = experiment_inputs()
    midway = build_midway(rows, ref)
    results = ROOT / "results"
    prices = yaml.safe_load((ROOT / "configs" / "compute_prices.yaml").read_text())
    return {
        **{name: midway[name] for name in (
            "replication.tex", "masking_dev.tex", "placement_confirmation.tex", "code_control.tex",
        )},
        "replication_summary.tex": tables.replication(rows, ref, compact=True),
        # Final-report versions: planned rows that were never run are dropped, and the arena is named for
        # what it does. The archived midway tables keep their original form.
        "masking_nonmath_dev.tex": final_tables.relabel(final_tables.drop_skeleton_rows(midway["masking_nonmath_dev.tex"], 1)),
        "rq2_paired_dev.tex": final_tables.relabel(final_tables.drop_skeleton_rows(midway["rq2_paired_dev.tex"], 3)),
        "soft_touched.tex": final_tables.relabel(midway["soft_touched.tex"]),
        "specref_decomposition_dev.tex": final_tables.drop_skeleton_rows(midway["specref_decomposition_dev.tex"], 1),
        "oracle_paired.tex": final_tables.oracle_paired(results),
        "reasoning_review.tex": final_tables.reasoning_review(results),
        "saved_mask_coverage.tex": final_tables.coverage(results),
        "judge_test_detail.tex": final_tables.heldout_paired(results),
        "judge_transport.tex": final_tables.transport(results),
        "router_labels.tex": final_tables.router_labels(results),
        "judge_dispositions.tex": final_tables.judge_dispositions(results),
        "oracle_proxy.tex": final_tables.oracle_proxy(results),
        "judge_prompt.tex": final_tables.judge_prompt(results),
        "compute.tex": tables.compute_project([(label, ROOT / "docs" / name) for label, name in LEDGERS], prices),
        "human_oracle.tex": final_tables.oracle(results),
        "human_error_summary.tex": final_tables.oracle(results, compact=True),
        "error_finders.tex": final_tables.finders(results),
        "router_development.tex": final_tables.router_dev(results),
        "router_features.tex": final_tables.router_dev(results, by_feature=True),
        "router_processbench.tex": final_tables.processbench(results),
        **final_tables.held_out(results),
        **final_tables.followup(results),
        **final_tables.code_masking(results, include_plus=True),
        "code_statement.tex": final_tables.code_statement(results),
        "judge_api.tex": final_tables.judge_api(results),
        "compute_projection.tex": tables.compute_projection(
            ROOT / "docs" / "compute_log.csv",
            yaml.safe_load((ROOT / "configs" / "compute_projection_final.yaml").read_text()), prices, aws=True,
            plan_file="configs/compute_projection_final.yaml"),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="fail if a table on disk is out of date")
    ap.add_argument("--report", choices=("midway", "final"), default="midway")
    ap.add_argument("--out", help="override the selected report's table directory")
    args = ap.parse_args()
    destination = args.out or f"reports/{args.report}/tables"
    out = ROOT / destination
    try:
        files = build_final() if args.report == "final" else build()
    except tables.TableError as exc:
        print(f"::error::{exc}")
        return 1
    stale = [n for n, t in files.items() if not (out / n).exists() or (out / n).read_text() != t]
    if args.check:
        if stale:
            print(f"::error::Out-of-date tables in {destination}: {', '.join(stale)}. Run `make tables` and commit them.")
            return 1
        print(f"All {len(files)} tables in {destination} are up to date.")
        return 0
    out.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (out / name).write_text(text)
    print(f"Wrote {len(files)} tables to {destination} ({len(stale)} changed).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
