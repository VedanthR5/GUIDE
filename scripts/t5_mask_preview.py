"""Preview finder-guided masks on the 64 pilot drafts, on CPU, before any refinement.

For every finder and every candidate policy, report the share of LLaDA tokens each mask would hide,
how often the finder abstains, and, on drafts with a human-localized first error, whether the mask
covers that line and its reviewed dependents. The policies are fixed in advance:

  line          the finder's first flagged line only (T7 found the oracle version never repaired)
  line+deps     that line plus later lines that reuse its stated values (numeric trace, no labels)
  line+tail     that line and every token after it

The human oracle rows use the adjudicated first error, with the human dependency set for line+deps.
Descriptive only. No refinement outcome is read and no policy parameter is chosen here.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from t5_prepare import read_rows, sha256  # noqa: E402

from guide.finder_masks import line_mask_tokens, trace_dependents  # noqa: E402
from guide.finder_metrics import wilson  # noqa: E402

ALIGNMENT = ROOT / "results/rq9_oracle_prep/pilot_alignment.json"
POLICIES = ("line", "line+deps", "line+tail")


def mask_for(policy, first, ranges, n_tokens, row, human_deps=None):
    if first is None:
        return []
    lines = [first]
    if policy == "line+deps":
        index = int(first[1:]) - 1
        traced = human_deps if human_deps is not None else [
            f"L{i + 1:03d}" for i in trace_dependents(row["draft"], row["question"], index)]
        lines += [line for line in traced if line in ranges]
    return line_mask_tokens(ranges, lines, n_tokens, tail_from=first if policy == "line+tail" else None)


def summarize(entries):
    def mean(values):
        return sum(values) / len(values) if values else None

    wrong = [e for e in entries if not e["scorer_correct"]]
    right = [e for e in entries if e["scorer_correct"]]
    localized = [e for e in wrong if e["covers_first"] is not None]
    with_deps = [e for e in localized if e["covers_deps"] is not None]
    k = sum(e["covers_first"] for e in localized)
    return {
        "n_wrong": len(wrong), "n_correct": len(right),
        "abstain_wrong": sum(not e["mask"] for e in wrong), "abstain_correct": sum(not e["mask"] for e in right),
        "masked_share_wrong_mean": mean([len(e["mask"]) / e["tokens"] for e in wrong]),
        "masked_share_correct_mean": mean([len(e["mask"]) / e["tokens"] for e in right]),
        "covers_first_error": {"numerator": k, "denominator": len(localized), "wilson_ci95": wilson(k, len(localized))},
        "covers_first_and_reviewed_dependents": {
            "numerator": sum(e["covers_first"] and e["covers_deps"] for e in with_deps), "denominator": len(with_deps)},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True, help="frozen T1 dev drafts.jsonl")
    parser.add_argument("--cases", type=Path, required=True, help="private per-draft rows from t5_compare.py")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    alignment = json.loads(ALIGNMENT.read_text())
    if alignment["drafts_sha256"] != sha256(args.cache):
        raise ValueError("Alignment map was built from different drafts")
    empty = sorted(r["id"] for r in alignment["records"] if not r["tokens"])
    records = {r["id"]: r for r in alignment["records"] if r["tokens"]}
    cases = {c["id"]: c for c in read_rows(args.cases) if c["id"] in records}
    drafts = {row["id"]: row for row in read_rows(args.cache) if row["id"] in cases}
    finders = ("checker", "entropy@0.10", "entropy_top1", "judge")
    results = {}
    for finder in (*finders, "human"):
        for policy in POLICIES:
            entries = []
            for pid, case in sorted(cases.items()):
                record, row = records[pid], drafts[pid]
                ranges = {line["line_id"]: tuple(line["tokens_half_open"]) for line in record["lines"]}
                gold = case["gold"]
                if finder == "human":
                    if gold["status"] != "localized":
                        continue
                    first, human_deps = gold["first_wrong_line_id"], gold["dependent_line_ids"]
                    if policy == "line+deps" and human_deps is None:
                        continue
                else:
                    flagged = case["predictions"][finder]
                    first, human_deps = (flagged[0] if flagged else None), None
                mask = set(mask_for(policy, first, ranges, record["tokens"], row, human_deps))
                covers_first = covers_deps = None
                if gold["status"] == "localized":
                    covers_first = set(range(*ranges[gold["first_wrong_line_id"]])) <= mask
                    if gold["dependent_line_ids"] is not None:
                        covers_deps = all(set(range(*ranges[d])) <= mask for d in gold["dependent_line_ids"])
                entries.append({"tokens": record["tokens"], "mask": sorted(mask), "scorer_correct": case["scorer_correct"],
                                "covers_first": covers_first, "covers_deps": covers_deps})
            results[f"{finder}/{policy}"] = summarize(entries)
    out = {
        "rq": "RQ6", "purpose": "CPU preview of finder-guided masks before refinement; descriptive only",
        "alignment_sha256": sha256(ALIGNMENT), "cases_sha256": sha256(args.cases),
        "n_drafts": len(cases), "excluded_empty_drafts": empty, "policies": list(POLICIES), "results": results,
    }
    with args.out.open("x", encoding="utf-8") as stream:
        json.dump(out, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
