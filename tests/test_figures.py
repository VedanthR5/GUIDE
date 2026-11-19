"""Report figures: drawn from final runs only, and still drawn as skeletons when no runs exist."""
import csv

import pytest

pytest.importorskip("matplotlib")

from test_results_tables import make_run  # noqa: E402

from guide import figures  # noqa: E402
from guide.results_index import load_runs  # noqa: E402
from guide.tables import TableError  # noqa: E402


def write_outcomes(run_dir, pairs):
    with (run_dir / "outcomes.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "before", "after", "outcome"])
        for i, (before, after) in enumerate(pairs):
            w.writerow([f"p{i}", before, after, ""])


def test_counts_come_from_outcomes(tmp_path):
    d = make_run(tmp_path, "s64", steps=64)
    write_outcomes(d, [(0, 1), (0, 1), (0, 0), (1, 0), (1, 1), (1, 1)])
    row = load_runs(tmp_path / "results")[0]
    fixed, broken, wrong, right = figures._counts(row)
    assert (fixed, broken, wrong, right) == (2, 1, 3, 3)


def test_seed_averaged_outcomes_count_fractionally(tmp_path):
    d = make_run(tmp_path, "graded", seeds=3)
    write_outcomes(d, [(0, 2 / 3), (1, 1 / 3)])
    fixed, broken, _, _ = figures._counts(load_runs(tmp_path / "results")[0])
    assert fixed == pytest.approx(2 / 3) and broken == pytest.approx(2 / 3)


def test_figures_draw_with_runs_and_as_skeletons(tmp_path):
    make_run(tmp_path, "s64", steps=64)
    make_run(tmp_path, "s8", steps=8)
    make_run(tmp_path, "topk30", split="dev", rq="RQ2", target=0.3, expand=False)
    rows = load_runs(tmp_path / "results")
    out = tmp_path / "fig"
    for path in (figures.fix_break_test(rows, out / "fb.pdf"), figures.fb_vs_budget(rows, "dev", out / "curve.pdf", 0.69),
                 figures.fix_break_test([], out / "fb_empty.pdf"), figures.fb_vs_budget([], "dev", out / "curve_empty.pdf")):
        assert path.exists() and path.read_bytes().startswith(b"%PDF")


def test_figures_are_reproducible(tmp_path):
    make_run(tmp_path, "s64", steps=64)
    rows = load_runs(tmp_path / "results")
    a = figures.fix_break_test(rows, tmp_path / "a.pdf").read_bytes()
    b = figures.fix_break_test(rows, tmp_path / "b.pdf").read_bytes()
    assert a == b


def test_two_final_runs_for_one_bar_is_an_error(tmp_path):
    make_run(tmp_path, "a", steps=64)
    make_run(tmp_path, "b", steps=64)
    with pytest.raises(TableError):
        figures.fix_break_test(load_runs(tmp_path / "results"), tmp_path / "x.pdf")
