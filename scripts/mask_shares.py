"""How much of each draft SpecRef's mask hides, broken into its parts (CPU only, no LLaDA model).

    python scripts/mask_shares.py --split dev      # needs cache/gsm8k_dev/drafts.jsonl
    python scripts/mask_shares.py --split test
    python scripts/mask_shares.py --split dev --limit 100   # the shared midway dev subset

Writes results/mask_shares_<split>.json, which `make tables` turns into
reports/midway/tables/mask_shares.tex. It needs only the cached drafts and LLaDA's tokenizer
(downloaded from Hugging Face; needs `pip install -e ".[gpu]"` or just transformers).
If the drafts were made on Modal, first run: modal volume get guide-data cache/gsm8k_<split> cache/

Parts: TopK 60% by entropy alone, the math window (strict and with . $ %), the tail rule
(past position 150), the fixed rules (math window + tail), and the full SpecRef mask.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from guide.align import transfer_scores  # noqa: E402
from guide.mask import share_breakdown  # noqa: E402


def summarize(per_draft: list[dict[str, float]], lengths: list[int]) -> dict:
    out = {}
    for key in per_draft[0]:
        observations = [d[key] for d in per_draft
                        if key != "specref_share_of_free" or d["free_tokens"] > 0]
        v = np.array(observations)
        out[key] = ({"mean": float(v.mean()), "median": float(np.median(v)),
                     "p10": float(np.quantile(v, 0.1)), "p90": float(np.quantile(v, 0.9))}
                    if len(v) else {"mean": None, "median": None, "p10": None, "p90": None})
    lens = np.array(lengths)
    out["drafts_without_free_tokens"] = int(sum(d["free_tokens"] == 0 for d in per_draft))
    out["llada_tokens"] = {"mean": float(lens.mean()), "median": float(np.median(lens)),
                           "p10": float(np.quantile(lens, 0.1)), "p90": float(np.quantile(lens, 0.9)),
                           "share_over_150": float((lens > 150).mean())}
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", required=True, choices=["dev", "test", "train"])
    ap.add_argument("--dataset", default="gsm8k")
    ap.add_argument("--cache", default="cache")
    ap.add_argument("--limit", type=int, default=None, help="fixed random subset, as in data.limit")
    ap.add_argument("--subset-seed", type=int, default=0)
    ap.add_argument("--cache-tag", default=None, help="e.g. smoke, to read cache/gsm8k_dev_smoke")
    args = ap.parse_args()
    tag = f"_{args.cache_tag}" if args.cache_tag else ""
    drafts = ROOT / args.cache / f"{args.dataset}_{args.split}{tag}" / "drafts.jsonl"
    if not drafts.exists():
        print(f"error: {drafts} not found. Run the draft stage first (or download it from the Modal volume).")
        return 1
    from transformers import AutoTokenizer

    from guide.data import problem_ids
    from guide.refine import MODEL_ID, tokenize_draft

    tok = AutoTokenizer.from_pretrained(MODEL_ID, trust_remote_code=True)
    by_id = {r["id"]: r for r in map(json.loads, drafts.read_text().splitlines()) if r}
    ids = problem_ids(args.split, args.limit, args.subset_seed, args.dataset)
    missing = [i for i in ids if i not in by_id]
    if missing:
        print(f"error: {len(missing)} problems have no cached draft (first: {missing[0]}).")
        return 1
    per_draft, lengths = [], []
    for pid in ids:
        r = by_id[pid]
        _, _, spans = tokenize_draft(tok, r["question"], r["draft"])
        scores = transfer_scores(r["token_spans"], r["entropy_norm"], spans)
        per_draft.append(share_breakdown(scores, [r["draft"][a:b] for a, b in spans]))
        lengths.append(len(spans))
    from guide.pipeline import ids_sha256

    result = {"dataset": args.dataset, "split": args.split, "n": len(per_draft), "limit": args.limit,
              "cache_tag": args.cache_tag, "subset_seed": args.subset_seed,
              "ids_sha256": ids_sha256(ids),
              "date": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
              "drafts_sha256": hashlib.sha256(drafts.read_bytes()).hexdigest()[:12],
              "settings": {"k": 0.6, "window": 2, "position_cutoff": 150},
              "shares": summarize(per_draft, lengths)}
    suffix = (f"_n{args.limit}" if args.limit else "") + tag
    out = ROOT / "results" / f"mask_shares_{args.split}{suffix}.json"
    out.write_text(json.dumps(result, indent=2))
    for key, v in result["shares"].items():
        if not isinstance(v, dict):
            print(f"{key:24s} {v}")
            continue
        if v["mean"] is None:
            print(f"{key:24s} undefined")
            continue
        print(f"{key:24s} mean {v['mean']:.3f}  median {v['median']:.3f}  p10 {v['p10']:.3f}  p90 {v['p90']:.3f}")
    print(f"Wrote {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
