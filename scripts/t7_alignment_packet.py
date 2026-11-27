"""Render the ten-case manual token alignment sheet from the frozen development map."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from t7_oracle_preflight import ROOT, alignment_review_ids, digest, keyed, pilot_map, rows

from guide.refine import MODEL_ID, tokenize_draft

FROZEN = ROOT / "results/rq9_oracle_prep/pilot_alignment.json"


def case_text(row, record, draft, ids, offsets):
    def token(index):
        start, end = offsets[index]
        return f'token {index} (ID {ids[index]}) [{start},{end}): {json.dumps(draft[start:end], ensure_ascii=False)}'

    lines = [f"## {row['id']}", "", "Decision (pass / flag): ____", "", "Notes: ____", "", "```text"]
    for line, mapped in zip(row["lines"], record["lines"], strict=True):
        line_id = line["line_id"]
        start, end = line["start"], line["end"]
        lines.append(f'{line_id} chars [{start},{end}): {json.dumps(line["text"], ensure_ascii=False)}')
        span = mapped["tokens_half_open"]
        if not span:
            lines.append("  No owned tokens. Flag for an explicit alignment decision.")
            continue
        first, stop = span
        lines.append(f"  Owned tokens [{first},{stop})")
        for index in sorted({first, stop - 1, *mapped["boundary_crossing_tokens"]}):
            owner = f" → {line_id} (crosses boundary)" if index in mapped["boundary_crossing_tokens"] else ""
            lines.append(f"  {token(index)}{owner}")
    lines.extend(["```", ""])
    return "\n".join(lines)


def render(packet_path, drafts_path):
    from transformers import AutoTokenizer

    frozen = json.loads(FROZEN.read_text())
    if frozen != pilot_map(packet_path, drafts_path):
        raise ValueError("Frozen alignment differs from token replay")
    records = keyed(frozen["records"])
    ids = alignment_review_ids(frozen["records"])
    packets, drafts = rows(packet_path), rows(drafts_path)
    tok = AutoTokenizer.from_pretrained(MODEL_ID, revision=frozen["tokenizer_revision"],
                                        local_files_only=True, trust_remote_code=True)
    header = f"""# T7 manual token alignment

Reviewer: ____

Review date: ____

Frozen map SHA-256: `{digest(FROZEN)}`

LLaDA tokenizer revision: `{frozen['tokenizer_revision']}`

Review the ten drafts below. For each line, check its quoted source text against the first and last assigned token and any marked boundary token. Offsets are zero-based and the right endpoint is excluded. A token that overlaps two lines belongs to the first line it overlaps. Token text comes from the original draft. Spaces and line breaks appear inside the quoted excerpts.

The first five drafts exercise boundary crossings. The next five exercise ordinary mappings. Mark each draft pass or flag and note any ambiguous assignment. Leave flagged cases out of the approval receipt until resolved. This sheet concerns token alignment only.

"""
    cases = []
    for ident in ids:
        d = drafts[ident]
        _, token_ids, offsets = tokenize_draft(tok, d["question"], d["draft"])
        cases.append(case_text(packets[ident], records[ident], d["draft"], token_ids, offsets))
    return header + "\n".join(cases)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("packet", "drafts", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    content = render(args.packet, args.drafts)
    with args.out.open("x") as f:
        f.write(content)


if __name__ == "__main__":
    main()
