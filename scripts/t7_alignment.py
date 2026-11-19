"""Map T5's blinded pilot lines to frozen LLaDA draft tokens on CPU."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from guide.align import line_token_ids  # noqa: E402
from guide.config import load_config  # noqa: E402
from guide.pipeline import run_ids  # noqa: E402
from guide.refine import MODEL_ID, tokenize_draft  # noqa: E402


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pilot_map(packet, drafts_path):
    from transformers import AutoTokenizer

    baseline = ROOT / "results/decomp_specref_dev"
    verification = json.loads((baseline / "verification.json").read_text())
    revision = json.loads((baseline / "runtime.json").read_text())["llada_revision"]
    if digest(drafts_path) != verification["drafts_sha256"]:
        raise ValueError("draft cache differs from T2")
    pilot = set(run_ids(load_config(ROOT / "configs/decomp_specref_dev.yaml")))
    requests = [json.loads(line) for line in packet.read_text().splitlines()]
    ids = {r["id"] for r in requests}
    if len(ids) != len(requests) or not ids or ids - pilot:
        raise ValueError("reviewer packet contains duplicate or nonpilot problem IDs")
    drafts = {r["id"]: r for r in map(json.loads, drafts_path.read_text().splitlines()) if r["id"] in ids}
    tok = AutoTokenizer.from_pretrained(MODEL_ID, revision=revision, local_files_only=True, trust_remote_code=True)
    index = []
    for row in requests:
        d = drafts[row["id"]]
        text = d["draft"]
        if hashlib.sha256(text.encode()).hexdigest() != row["draft_sha256"] or d["question"] != row["question"]:
            raise ValueError(f"draft identity mismatch on {row['id']}")
        _, token_ids, offsets = tokenize_draft(tok, d["question"], text)
        lines = row["lines"]
        groups = line_token_ids([(line["start"], line["end"]) for line in lines], offsets)
        entries = []
        for i, (line, group) in enumerate(zip(lines, groups, strict=True)):
            start, end = line["start"], line["end"]
            whole_start, whole_end = d["line_spans"][i]
            if not (start == whole_start < end <= whole_end) or line["line_id"] != f"L{i + 1:03d}":
                raise ValueError(f"unexpected frozen line span on {row['id']}")
            if text[start:end] != line["text"]:
                raise ValueError(f"line text differs on {row['id']}")
            crossing = [t for t in group if offsets[t][0] < start or offsets[t][1] > end]
            if group and group != list(range(group[0], group[-1] + 1)):
                raise ValueError("noncontiguous line tokens")
            entries.append({"line_id": line["line_id"], "chars": [start, end],
                            "tokens_half_open": [group[0], group[-1] + 1] if group else None,
                            "boundary_crossing_tokens": crossing})
        index.append({"id": d["id"], "draft_sha256": row["draft_sha256"], "tokens": len(token_ids), "lines": entries})
    return {"packet_sha256": digest(packet), "drafts_sha256": digest(drafts_path), "tokenizer_revision": revision,
            "drafts": len(index), "lines": sum(len(row["lines"]) for row in index), "records": index}


def main():
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--packet", required=True, type=Path)
    arg.add_argument("--drafts", required=True, type=Path)
    arg.add_argument("--out", required=True, type=Path)
    args = arg.parse_args()
    result = pilot_map(args.packet, args.drafts)
    if args.out.exists():
        if json.loads(args.out.read_text()) != result:
            raise ValueError("existing alignment differs from replay")
    else:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("x") as f:
            f.write(json.dumps(result, separators=(",", ":")) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "records"}))


if __name__ == "__main__":
    main()
