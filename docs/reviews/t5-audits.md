# T5 human reviews still needed

Four reviews block parts of RQ6. Agents prepared the packets but cannot fill them in. Each review takes one person roughly 30 to 60 minutes. Keep every decision in your own response file. Never edit the frozen reference, the locked returns or another reviewer's file.

| Review | Size | Blocks | Packet |
|---|---|---|---|
| 1. Judge audit | 20 dev drafts | Reporting the LLM judge (TA requirement) | private `finder_evaluation/audits/judge_audit.md` and `judge_audit_responses.csv` |
| 2. Checker audit | 20 dev drafts, 24 flags | Reporting checker precision (T5 step 1) | private `finder_evaluation/audits/checker_audit.md` and `checker_audit_responses.csv` |
| 3. Train arithmetic flags | 39 flags in 36 train drafts | Fitting any protocol-labeled router | [arithmetic_review.md](../../data/labels/rq6_train/arithmetic_review.md) and [arithmetic_review_responses.csv](../../data/labels/rq6_train/arithmetic_review_responses.csv) |
| 4. Label provenance note | one paragraph | Interpreting judge agreement | reply in the PR |

The private files sit in the team's T5 intake directory, next to the frozen human reference. Copy the response CSV, fill in the copy and save it under a new name that includes your name. Don't overwrite the blank file.

## 1. Judge audit

The judge is GPT-6.1 Terra at medium reasoning. It read only the question and numbered draft, with no answer key. For each of the 20 preselected drafts, read the draft and the saved decision. Then fill in `status_supported`, `first_line_supported` and `error_type_supported` with `yes`, `no`, `unknown` or `n/a`, and explain every `no` in one sentence. Judge the decision on its merits. Don't compare it with the frozen labels. Someone who did not adjudicate the reference should do this audit if possible.

## 2. Checker audit

For each flagged equation, classify it as a real arithmetic error, a parsing artifact, defensible rounding or uncertain. If it is real, say whether it is the first substantive error or a later one. The packet instructions give the exact column values.

## 3. Train arithmetic flags

These are the only allowed positive labels for the protocol router. The checker recomputed an equation on each listed line and got a different number. Decide whether the line really contains an arithmetic mistake as written (`arithmetic_error`), is a parsing artifact or allowed rounding (`not_an_error`), or can't be decided (`unsure`). Give a short rationale for every row. The packet hides the answer key and the score on purpose. When the sheet is complete, an agent ingests it with

    python scripts/t5_train_labels.py --cache-dir <train cache> ingest \
      --responses <your completed csv> --reviewer "<your name>" --out data/labels/rq6_train/arithmetic_verified.jsonl

Ingestion refuses a sheet that skips any row, lacks a rationale or names no reviewer.

## 4. Label provenance note

The Primary A, Primary B and adjudication rationales share one sentence template ("Correct answer is X. ... L00n ..."), and the second reader's do not. The instructions don't prescribe that template. Please state in the PR how those returns were written, for example whether a drafting aid or a language model helped. If a GPT-family model helped draft the labels, agreement between the GPT-family judge and the reference partly measures agreement between two models, so the comparison with the second reader becomes the main check of the judge. Record any such use in `docs/ai_use_log.md`.
