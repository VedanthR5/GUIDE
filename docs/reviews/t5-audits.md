# T5 human reviews

Label provenance for the five independent returns and the adjudication is confirmed by the team (owner confirmation on [PR 33](https://github.com/VedanthR5/GUIDE/pull/33), 2026-11-27). Keep every review and annotation record as it is. Never edit the frozen reference, the locked returns or another reviewer's file.

| Review | Size | Status | Packet |
|---|---|---|---|
| Train arithmetic flags | 39 flags in 36 train drafts | **Needed** to fit the protocol router | [arithmetic_review.md](../../data/labels/rq6_train/arithmetic_review.md) and [arithmetic_review_responses.csv](../../data/labels/rq6_train/arithmetic_review_responses.csv) |
| Checker audit | 20 dev drafts, 24 flags | Open (T5 step 1) | private `finder_evaluation/audits/checker_audit.md` and `checker_audit_responses.csv` |
| Separate judge audit | 20 dev drafts | **Not scheduled** at the owner's request. Not performed. Scope change pending team approval (`decisions.md`, 2026-11-27) | private `finder_evaluation/audits/judge_audit.md`, kept unchanged |

The private files sit in the team's T5 intake directory, next to the frozen human reference. Copy a response CSV, fill in the copy and save it under a new name that includes your name. Don't overwrite the blank file.

## Train arithmetic flags

These are the only allowed positive labels for the protocol router. The checker recomputed an equation on each listed line and got a different number. Decide whether the line really contains an arithmetic mistake as written (`arithmetic_error`), is a parsing artifact or allowed rounding (`not_an_error`), or can't be decided (`unsure`). Give a short rationale for every row. The packet hides the answer key and the score on purpose. When the sheet is complete, an agent ingests it with

    python scripts/t5_train_labels.py --cache-dir <train cache> ingest \
      --responses <your completed csv> --reviewer "<your name>" --out data/labels/rq6_train/arithmetic_verified.jsonl

Ingestion refuses a sheet that skips any row, lacks a rationale or names no reviewer.

## Checker audit

For each flagged equation, classify it as a real arithmetic error, a parsing artifact, defensible rounding or uncertain. If it is real, say whether it is the first substantive error or a later one. The packet instructions give the exact column values.
