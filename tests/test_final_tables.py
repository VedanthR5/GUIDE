"""Check approval gating and rendering against the frozen report-safe artifacts."""
import json
import shutil
from pathlib import Path

from guide import final_tables

RESULTS = Path(__file__).resolve().parents[1] / "results"


def test_final_tables_gate_frozen_results(tmp_path):
    artifacts = (
        final_tables.ORACLE, final_tables.TEST, "rq6_finders_dev", "rq6_router_dev", "rq6_processbench",
    )
    for name in artifacts:
        shutil.copytree(RESULTS / name, tmp_path / name, ignore=shutil.ignore_patterns("*.pdf", "*.jsonl", "*.csv"))

    def render():
        return (
            final_tables.oracle(tmp_path), *final_tables.held_out(tmp_path).values(), final_tables.finders(tmp_path),
            final_tables.router_dev(tmp_path), final_tables.processbench(tmp_path),
        )

    # Exercise both states in scratch copies, independent of the current approval status.
    def mark_approved(approved):
        for name in artifacts[:2]:
            path = tmp_path / name / "manifest.json"
            manifest = json.loads(path.read_text())
            manifest["config"]["final"] = approved
            path.write_text(json.dumps(manifest))
        for name in artifacts[2:]:
            for path in (tmp_path / name).glob("summary*.json"):
                summary = json.loads(path.read_text())
                if approved:
                    summary["final"] = True
                else:
                    summary.pop("final", None)
                path.write_text(json.dumps(summary))

    mark_approved(False)
    for table in render():
        assert "Pending team approval" in table
        assert r"\begin{tabular}" not in table
    mark_approved(True)

    oracle, test, paired, finders, router, processbench = render()
    assert "11/31" in oracle and "2/8" in oracle
    assert "62.3 & 225/696 & 26/623" in test
    assert "+10.7 & [+8.6, +12.9]" in paired
    assert "33/34" in finders
    assert router.count("7/34") == 2
    assert "9/34" in router
    assert "/43" not in router
    assert "ProcessBench F1" in processbench
    assert " & 0.89 " in processbench


def test_code_tables_gate_and_keep_budget_distinctions(tmp_path):
    for name in (final_tables.CODE_MASKING, final_tables.CODE_STATEMENT, "t3_code_freeze"):
        (tmp_path / name).mkdir()
    for name, file in ((final_tables.CODE_MASKING, "paired_summary.json"),
                       (final_tables.CODE_STATEMENT, "paired_summary.json"),
                       ("t3_code_freeze", "t3c_manifest.json")):
        shutil.copy(RESULTS / name / file, tmp_path / name / file)

    def mark_approved(approved):
        for name in (final_tables.CODE_MASKING, final_tables.CODE_STATEMENT):
            path = tmp_path / name / "paired_summary.json"
            summary = json.loads(path.read_text())
            summary["final"] = approved
            path.write_text(json.dumps(summary))

    def render():
        return (*final_tables.code_masking(tmp_path).values(), final_tables.code_statement(tmp_path))

    mark_approved(False)
    for table in render():
        assert "Pending team approval" in table
        assert r"\begin{tabular}" not in table
    mark_approved(True)
    masking, paired, statement = render()
    # Requested and realized budgets stay separate, and Soft keeps strength and touched share apart.
    assert "Full SpecRef & none & 0.79 / 0.80 & 0.79 / 0.80 & 3/10 & 3/8 & 6/38 & 6/16" in masking
    assert "Soft & 0.30 & 0.29 / 0.31 & 1.00 / 1.00 & 2/23 & 1/20 & 3/51 & 3/19" in masking
    assert "Graded & 0.30 & 0.30 / 0.30 & 0.30 / 0.30 & 2.67/0" in masking
    assert "TopK & -13.3 [-21.4, -5.3]" in paired
    assert "Budgets differ between policies" in paired
    assert "MBPP & Full SpecRef & 0.80 & 0.37 & 85 & 8/5 of 326 & 28/9 of 174 & 26/9 & +10.9 [+5.7, +16.7] & $<$0.001" in statement
    assert "exactly the same count" in statement
