"""Replay frozen T2 masks and score saved edits against reviewed first-error spans."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from t7_alignment import ROOT, digest
from t7_oracle_preflight import rows

from guide.answers import SCORER_VERSION, extract_with_method, normalize_number
from guide.evaluate import bootstrap_ci, mcnemar_exact
from guide.pipeline import _free_tokens, _make_mask, ids_sha256, masked_view, problem_seed, run_ids
from guide.refine import MODEL_ID, tokenize_draft

BASELINE = "decomp_specref_dev"
JOINT = ("covered_fixed", "covered_wrong", "missed_fixed", "missed_wrong")


def error_coverage(tokens, hide, strength):
    if (not tokens or tokens != sorted(set(tokens))
            or any(type(index) is not int or not 0 <= index < len(hide) for index in tokens)):
        raise ValueError("Invalid first-error token indices")
    touched = hide if strength is None else strength > 0
    metrics = {"fully_touched": bool(touched[tokens].all()), "positive_share": float(touched[tokens].mean())}
    if strength is not None:
        metrics.update(mean_strength=float(strength[tokens].mean()), minimum_strength=float(strength[tokens].min()))
    return metrics


def coverage_summary(seed_results):
    """Weight drafts equally, and resample each whole draft with all of its seed outcomes."""
    if not seed_results:
        return None
    joint = np.zeros((len(seed_results), len(JOINT)))
    for i, seeds in enumerate(seed_results):
        for seed in seeds:
            cell = (0 if seed["fully_touched"] else 2) + (0 if seed["correct"] else 1)
            joint[i, cell] += 1 / len(seeds)
    totals = joint.sum(axis=0)
    rng = np.random.default_rng(0)
    draws = joint[rng.integers(0, len(joint), size=(2000, len(joint)))].sum(axis=1)

    def conditional(col):
        n = float(totals[col:col + 2].sum())
        denominator = draws[:, col:col + 2].sum(axis=1)
        nonempty = denominator > 0
        return {"fixed": float(totals[col]), "denominator": n,
                "rate": float(totals[col] / n) if n else None,
                "ci95": np.quantile(draws[nonempty, col] / denominator[nonempty], [0.025, 0.975]).tolist()
                if nonempty.any() else None}

    return {"n_drafts": len(joint), "joint_draft_equivalent_counts": dict(zip(JOINT, totals.tolist(), strict=True)),
            "given_coverage": conditional(0), "without_coverage": conditional(2)}


def score(text, gold):
    value, method = extract_with_method(text)
    return int(value is not None and value == gold), str(value) if value is not None else None, method


def replay_record(draft, stored, spans, rule, seeds, steps, error_tokens=None):
    ident, text = draft["id"], draft["draft"]
    texts = [text[start:end] for start, end in spans]
    gold = normalize_number(draft["gold"])
    if score(text, gold) != (stored["before"], stored["draft_extracted_answer"], stored["draft_extract_method"]):
        raise ValueError(f"{ident}: saved draft outcome differs from scorer")
    edits = stored["seed_edits"]
    if [row["seed"] for row in edits] != seeds or stored["edited"] != edits[0]["edited"]:
        raise ValueError(f"{ident}: saved seed order or first edit differs")
    counts = stored["counts"] if isinstance(stored["counts"], list) else [stored["counts"]]
    if len(counts) != len(seeds):
        raise ValueError(f"{ident}: wrong number of saved mask counts")
    replayed, weighted, touched, free_shares = [], [], [], []
    free = _free_tokens(rule, texts, len(spans))
    for i, (seed, edit, expected) in enumerate(zip(seeds, edits, counts, strict=True)):
        rng = np.random.default_rng(problem_seed(seed, ident))
        hide, strength, actual = _make_mask(rule, draft["token_spans"], draft["entropy_norm"], spans, texts, rng)
        if actual != expected:
            raise ValueError(f"{ident}, seed {seed}: saved mask counts differ from replay")
        if i == 0 and stored["masked_view"] != masked_view(text, spans, hide):
            raise ValueError(f"{ident}: saved masked view differs from replay")
        expected_score = (edit["correct"], edit["extracted_answer"], edit["extract_method"])
        if edit["scorer_version"] != SCORER_VERSION or score(edit["edited"], gold) != expected_score:
            raise ValueError(f"{ident}, seed {seed}: saved edit outcome differs from scorer")
        weights = hide if strength is None else strength
        weighted.append(float(weights.mean()) if len(weights) else 0.0)
        touched.append(float(hide.mean()) if len(hide) else 0.0)
        if free is not None and free.any():
            free_shares.append(float(weights[free].mean()))
        entry = {"seed": seed, "correct": edit["correct"], "tokens": actual["tokens"], "hidden": actual["hidden"]}
        if error_tokens is not None:
            entry.update(error_coverage(error_tokens, hide, strength))
        replayed.append(entry)
    averages = {"after": np.mean([r["correct"] for r in replayed]), "masked_share": np.mean(weighted),
                "touched_share": np.mean(touched),
                "forward_passes": np.mean([min(steps, r["hidden"]) for r in replayed])}
    if free_shares:
        averages["free_masked_share"] = np.mean(free_shares)
    elif stored["free_masked_share"] is not None:
        raise ValueError(f"{ident}: unexpected nonempty free-mask denominator")
    if any(stored[key] is None or not np.isclose(value, stored[key], atol=1e-12, rtol=0)
           for key, value in averages.items()):
        raise ValueError(f"{ident}: saved averages differ from replay")
    return replayed


def reviewed_spans(plan_path, draft_hash, revision, drafts, alignment_path: Path):
    if plan_path is None:
        return {}
    plan = json.loads(plan_path.read_text())
    sources = plan["source_sha256"]
    alignment = json.loads(alignment_path.read_text())
    if (sources["drafts"] != draft_hash or sources["alignment"] != digest(alignment_path)
            or sources["packet"] != alignment["packet_sha256"] or plan["scorer"] != SCORER_VERSION
            or plan["llada_revision"] != revision):
        raise ValueError("Oracle plan source hashes or frozen settings differ from the T2 pilot")
    aligned = {r["id"]: r for r in alignment["records"]}
    spans = {}
    for row in plan["records"]:
        ident = row["id"]
        if ident not in aligned or ident not in drafts or ident in spans:
            raise ValueError(f"{ident}: invalid or repeated plan ID")
        expected_hash = hashlib.sha256(drafts[ident]["draft"].encode()).hexdigest()
        if row["draft_sha256"] != expected_hash or aligned[ident]["draft_sha256"] != expected_hash:
            raise ValueError(f"{ident}: plan draft hash differs from frozen draft")
        tokens = row["masks"]["first_error"]
        if not tokens or not any(
            line["tokens_half_open"] and tokens == list(range(*line["tokens_half_open"]))
            for line in aligned[ident]["lines"]
        ):
            raise ValueError(f"{ident}: plan mask does not map to a frozen pilot line")
        spans[ident] = tokens
    if not spans or plan["eligible"] != len(spans):
        raise ValueError("Oracle plan needs a nonempty, consistent reviewed cohort")
    return spans


def mean_span_metrics(seeds_by_draft):
    if not seeds_by_draft:
        return None
    keys = ["positive_share"]
    if "mean_strength" in seeds_by_draft[0][0]:
        keys.extend(("mean_strength", "minimum_strength"))
    return {key: float(np.mean([np.mean([seed[key] for seed in seeds]) for seeds in seeds_by_draft]))
            for key in keys}


def break_summary(records, baseline, outcome_by_id):
    """Describe pairs by draft ID. Mask counts and arenas can differ."""
    correct = [ident for ident, row in records.items() if row["before"] == 1]
    broken = np.array([1 - records[ident]["after"] for ident in correct])
    delta = broken - np.array([1 - baseline[ident]["after"] for ident in correct])
    base_seed = [1 - baseline[ident]["seed_edits"][0]["correct"] for ident in correct]
    first_seed = [1 - outcome_by_id[ident][0]["correct"] for ident in correct]
    return {"n_initially_correct": len(correct), "broken_draft_equivalents": float(broken.sum()),
            "break_rate": float(broken.mean()),
            "descriptive_pair_vs_full_specref": {
                "delta": float(delta.mean()), "ci95": bootstrap_ci(delta), "first_seed_mcnemar": mcnemar_exact(base_seed, first_seed),
            },
            "drafts": [
                {"id": ident, "masked_share": records[ident]["masked_share"],
                 "touched_share": records[ident]["touched_share"], "outcomes": outcome_by_id[ident]}
                for ident in correct
            ]}


def analyze(drafts_path, plan_path):
    from transformers import AutoTokenizer

    baseline_dir = ROOT / "results" / BASELINE
    reference = json.loads((baseline_dir / "verification.json").read_text())
    base_manifest = json.loads((baseline_dir / "manifest.json").read_text())
    revision = json.loads((baseline_dir / "runtime.json").read_text())["llada_revision"]
    draft_hash = digest(drafts_path)
    if draft_hash != reference["drafts_sha256"]:
        raise ValueError("Draft cache differs from frozen T2")
    ids = run_ids(base_manifest["config"])
    if ids_sha256(ids) != reference["ids_sha256"]:
        raise ValueError("Pilot IDs differ from frozen T2")
    drafts = rows(drafts_path)
    base_records = rows(baseline_dir / "per_problem.jsonl")
    alignment_path = ROOT / "results/rq9_oracle_prep/pilot_alignment.json"
    error = reviewed_spans(plan_path, draft_hash, revision, drafts, alignment_path)
    if any(ident not in base_records or base_records[ident]["before"] != 0 for ident in error):
        raise ValueError("The reviewed coverage cohort must belong to the initially wrong T2 pilot")
    tok = AutoTokenizer.from_pretrained(MODEL_ID, revision=revision, local_files_only=True, trust_remote_code=True)
    spans = {ident: tokenize_draft(tok, drafts[ident]["question"], drafts[ident]["draft"])[2] for ident in ids}
    reports = {}
    for manifest_path in sorted((ROOT / "results").glob("*/manifest.json")):
        path = manifest_path.parent
        if not path.name.startswith(("decomp_", "m_")):
            continue
        manifest = json.loads(manifest_path.read_text())
        cfg = manifest["config"]
        proof = json.loads((path / "verification.json").read_text())
        record_hash = digest(path / "per_problem.jsonl")
        if (cfg["data"] != base_manifest["config"]["data"] or manifest["ids_sha256"] != reference["ids_sha256"]
                or proof["ids_sha256"] != reference["ids_sha256"] or proof["drafts_sha256"] != draft_hash
                or not draft_hash.startswith(manifest["drafts_sha256"])
                or proof["per_problem_sha256"] != record_hash
                or manifest["scorer_version"] != SCORER_VERSION):
            raise ValueError(f"{path.name}: result identity differs from verified T2 pilot")
        runtime_path = path / "runtime.json"
        if runtime_path.exists() and json.loads(runtime_path.read_text())["llada_revision"] != revision:
            raise ValueError(f"{path.name}: result uses a different LLaDA revision")
        records = rows(path / "per_problem.jsonl")
        if set(records) != set(ids) or any(records[i]["before"] != base_records[i]["before"] for i in ids):
            raise ValueError(f"{path.name}: pilot membership or initial outcomes differ")
        seeds, steps = cfg["refine"]["seeds"], cfg["refine"]["steps"]
        rule = cfg["mask"]
        replayed = {i: replay_record(drafts[i], records[i], spans[i], rule, seeds, steps, error.get(i)) for i in ids}
        cohort = [{"id": i, "first_error_tokens": error[i], "outcomes": replayed[i]} for i in ids if i in error]
        seed_results = [row["outcomes"] for row in cohort]
        soft = rule["name"] == "soft"
        reports[path.name] = {
            "choose_from": rule.get("choose_from", "all"), "specref_expand": rule.get("specref_expand", False),
            "mask_rule": rule["name"], "seeds": seeds, "steps": steps,
            "coverage_definition": ("whole_span_positive_strength (touch diagnostic)"
                                    if soft else "whole_span_hidden"),
            "manifest_sha256": digest(manifest_path), "per_problem_sha256": record_hash,
            "runtime_revision_recorded": runtime_path.exists(), "n_problems_replayed": len(replayed),
            "n_seed_edits_replayed": len(replayed) * len(seeds),
            "coverage_and_fixing": coverage_summary(seed_results), "span_metrics": mean_span_metrics(seed_results),
            "localized_wrong_drafts": cohort,
            "breaks": break_summary(records, base_records, replayed),
        }
    return {"source_sha256": {"drafts": draft_hash, "plan": digest(plan_path) if plan_path else None},
            "break_comparisons": "Descriptive pairs by draft ID. Mask counts and arenas can differ.",
            "ids_sha256": reference["ids_sha256"], "llada_tokenizer_revision": revision, "scorer": SCORER_VERSION,
            "n_localized_wrong": len(error), "runs": reports}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--drafts", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plan", type=Path, help="Verified CPU oracle preflight plan")
    mode.add_argument("--replay-only", action="store_true", help="Check saved edits before human reviews arrive")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = analyze(args.drafts, args.plan)
    with args.out.open("x") as out:
        json.dump(report, out, allow_nan=False, indent=2, sort_keys=True)
        out.write("\n")
    print(f"Replayed {len(report['runs'])} T2 runs. Reviewed first-error spans: {report['n_localized_wrong']}.")


if __name__ == "__main__":
    main()
