"""Generate the bounded T0b stop and cap-check evidence on CPU.

python scripts/summarize_t0b_revision.py --references PATH/TO/gsm8k-train.jsonl
The nine-row cap cache must already be downloaded. No models are run here.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from guide.answers import SCORER_VERSION, STOP_STRINGS, extract_with_method, trim_at_stop  # noqa: E402
from guide.config import load_config  # noqa: E402
from guide.pipeline import _make_mask, run_ids  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "results/t0b_current_refine_s64"
CAP = ROOT / "results/t0b_current_cap384_draft"
CACHE = ROOT / "cache/gsm8k_dev_t0b_current_cap384_v2"


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def marker_audit(references):
    solutions = rows(references)
    dev = json.loads((ROOT / "data/splits/gsm8k_splits.json").read_text())["dev"]
    drafts, sources = [], {}
    for arm in ("current", "boxed"):
        path = ROOT / f"results/t0b_{arm}_refine_s64/review_input.jsonl"
        sources[str(path.relative_to(ROOT))] = digest(path)
        drafts.extend({"arm": arm, **r} for r in rows(path) if r["kind"] == "draft")
    assert len(drafts) == 100 and len(dev) == 500
    markers = []
    for marker in STOP_STRINGS:
        hits = []
        for row in drafts:
            start = 0
            while (pos := row["text"].find(marker, start)) >= 0:
                hits.append(
                    dict(
                        arm=row["arm"],
                        id=row["id"],
                        position=pos,
                        before=row["text"][max(0, pos - 240) : pos],
                        heading=row["text"][pos:].splitlines()[1],
                    )
                )
                start = pos + len(marker)
        ref_hits = [i for i in dev if marker in solutions[i]["answer"]]
        assert not ref_hits, (marker, ref_hits)
        markers.append(dict(marker=marker, pilot_hits=hits, reference_hits=ref_hits))
    result = dict(
        scorer_version=SCORER_VERSION,
        pilot_drafts_scanned=100,
        reference_solutions_scanned=500,
        reference_split="dev",
        reference_file_sha256=digest(references),
        sources_sha256=sources,
        reference_source="https://github.com/openai/grade-school-math/blob/master/grade_school_math/data/train.jsonl",
        markers=markers,
        numbered_question_headings_preserved=sum("Question 1:" in r["text"] for r in drafts),
    )
    (RUN / f"stop_audit.{SCORER_VERSION}.json").write_text(json.dumps(result, indent=2) + "\n")


def cap_summary():
    from transformers import AutoTokenizer

    from guide.refine import MODEL_ID, tokenize_draft

    old = {r["id"]: r for r in rows(ROOT / "cache/gsm8k_dev_t0b_current/drafts.jsonl")}
    new = {r["id"]: r for r in rows(CACHE / "drafts.jsonl")}
    config = load_config(ROOT / "configs/t0b_current_cap384_draft.yaml")
    capped = {pid for pid, r in old.items() if r["stop_reason"] == "max_tokens"}
    manifest = json.loads((RUN / "manifest.json").read_text())
    assert config["mask"] == manifest["config"]["mask"]
    assert config["refine"] == manifest["config"]["refine"]
    original_rows = {r["id"]: r for r in rows(RUN / "per_problem.jsonl")}
    assert len(capped) == 9 and new.keys() == capped == set(run_ids(config))
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID, trust_remote_code=True, local_files_only=True)
    import numpy as np

    evidence = []
    total_old = total_new = total_raw = 0
    work_old = work_new = work_raw = 0
    attention_old = attention_new = attention_raw = 0

    def token_work(row, text):
        prompt, ids, spans = tokenize_draft(tokenizer, row["question"], text)
        hide, _, _ = _make_mask(
            config["mask"],
            row["token_spans"],
            row["entropy_norm"],
            spans,
            [text[a:b] for a, b in spans],
            np.random.default_rng(0),
        )
        passes = min(config["refine"]["steps"], int(hide.sum()))
        return len(prompt) + len(ids), passes

    for pid, row in old.items():
        text256, _ = trim_at_stop(row["draft"])
        text384 = new[pid]["draft"] if pid in new else text256
        prompt, old_ids, _ = tokenize_draft(tokenizer, row["question"], text256)
        _, raw_ids, _ = tokenize_draft(tokenizer, row["question"], row["draft"])
        _, new_ids, _ = tokenize_draft(tokenizer, row["question"], text384)
        total_old += len(prompt) + len(old_ids)
        total_new += len(prompt) + len(new_ids)
        total_raw += len(prompt) + len(raw_ids)
        old_length, old_passes = token_work(row, text256)
        new_length, new_passes = token_work(new.get(pid, row), text384)
        raw_length, raw_passes = token_work(row, row["draft"])
        assert raw_passes == original_rows[pid]["forward_passes"]
        assert len(raw_ids) == original_rows[pid]["counts"]["tokens"]
        work_old += old_length * old_passes
        work_new += new_length * new_passes
        work_raw += raw_length * raw_passes
        attention_old += old_length**2 * old_passes
        attention_new += new_length**2 * new_passes
        attention_raw += raw_length**2 * raw_passes
        if pid in new:
            n = new[pid]
            value, method = extract_with_method(n["draft"])
            evidence.append(
                dict(
                    id=pid,
                    scorer_version=SCORER_VERSION,
                    stop_reason=n["stop_reason"],
                    kept_phi2_tokens=len(n["token_ids"]),
                    draft_seconds=n["draft_seconds"],
                    projected_refine_passes=new_passes,
                    llada_draft_tokens=len(new_ids),
                    llada_sequence_tokens=len(prompt) + len(new_ids),
                    widened_256_llada_sequence_tokens=len(prompt) + len(old_ids),
                    extracted_answer=str(value) if value is not None else None,
                    extract_method=method,
                    ending=n["draft"][-320:],
                )
            )
    CAP.mkdir(exist_ok=True)
    (CAP / f"cap_readings.{SCORER_VERSION}.json").write_text(json.dumps(evidence, indent=2) + "\n")
    # Model-free cost proxies, calibrated only against saved S64 timing.
    # Pass counts are computed by the existing mask on CPU. No LLaDA inference.
    original = json.loads((RUN / "metrics.json").read_text())
    ratio = total_new / total_old
    import yaml

    price = yaml.safe_load((ROOT / "configs/compute_prices.yaml").read_text())["modal"]["L40S"]
    # Use the same original-pilot seconds per token position, not a claimed benchmark.
    seconds_per_position_pass = original["seconds"] / work_raw
    extra_seconds = (work_new - work_old) * seconds_per_position_pass
    attention_extra_seconds = (attention_new - attention_old) * original["seconds"] / attention_raw
    result = dict(
        scorer_version=SCORER_VERSION,
        split="dev",
        final=False,
        source_cache_sha256=digest(CACHE / "drafts.jsonl"),
        source_settings=json.loads((CACHE / "draft_settings.json").read_text()),
        original_pilot_sequence_positions=total_raw,
        widened_256_sequence_positions=total_old,
        replacement_384_sequence_positions=total_new,
        added_sequence_positions=total_new - total_old,
        whole_pilot_sequence_ratio=ratio,
        widened_256_token_passes=work_old,
        replacement_384_token_passes=work_new,
        original_pilot_token_passes=work_raw,
        token_pass_ratio=work_new / work_old,
        attention_work_ratio=attention_new / attention_old,
        attention_only_extra_seconds_proxy=attention_extra_seconds,
        whole_pilot_linear_extra_seconds_estimate=extra_seconds,
        l40s_rate_from_repo_usd_per_hour=price,
        whole_pilot_linear_extra_usd_estimate=extra_seconds / 3600 * price,
        original_refine_seconds=original["seconds"],
        draft_seconds=sum(r["draft_seconds"] for r in new.values()),
        estimate_caveat="Token-position-times-pass proxy, not a measured LLaDA runtime. Uses question plus entire draft at every pass. "
        "Compares 384 replacements with scoring-time-widened 256 texts, so stop savings are separate. "
        "The separate quadratic attention proxy is also not a bound or measured runtime. Attention can grow faster than linearly. Changing 256 to 384 gives up to 50% more generated Phi-2 tokens per cap hit, "
        "not a measured 50% refine-time increase. No refine was run for the cap check.",
    )
    (CAP / f"cap_summary.{SCORER_VERSION}.json").write_text(json.dumps(result, indent=2) + "\n")
    # Commit a compact text-only cache copy for reviewing endings without heavy features.
    (CAP / "draft_texts.jsonl").write_text(
        "".join(
            json.dumps({k: r[k] for k in ("id", "question", "draft", "stop_reason", "draft_seconds", "scorer_version")})
            + "\n"
            for r in new.values()
        )
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--references", type=Path, required=True)
    args = parser.parse_args()
    marker_audit(args.references)
    if (CACHE / "drafts.jsonl").exists():
        cap_summary()
