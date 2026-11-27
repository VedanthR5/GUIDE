# T5 human reviews: one handoff

Label provenance for the five independent returns and the adjudication is confirmed by the team (owner confirmation on [PR 33](https://github.com/VedanthR5/GUIDE/pull/33), 2026-11-27). Keep every review and annotation record as it is. Never edit the frozen reference, the locked returns or another reviewer's file.

| Review | Size | Status | Blocks | Packet |
|---|---|---|---|---|
| Train arithmetic flags | 39 flags in 36 train drafts | **Done** (Vedanth Ramanathan, commit f9f33ee). 24 confirmed, 15 rejected as parsing artifacts or correct rounding | Nothing now. Unblocked the protocol router | [arithmetic_review_responses.csv](../../data/labels/rq6_train/arithmetic_review_responses.csv), ingested as [arithmetic_verified.jsonl](../../data/labels/rq6_train/arithmetic_verified.jsonl) |
| Judge train-label audit | 20 train drafts the judge localized | **Needed** | Reporting the judge-supervised routers. More than 5 rejections withdraws them | `data/labels/rq6_train/judge_train_audit.md` and `judge_train_audit_responses.csv` |
| Checker audit | 20 dev drafts, 24 flags | **Needed** (T5 step 1) | The step 1 acceptance check only. No model or result depends on it | private `finder_evaluation/audits/checker_audit.md` and `checker_audit_responses.csv` |
| Second-person check of numbers | every number in the T5 card and PR | **Needed** (protocol rule 8) | Report eligibility | the `results/rq6_*` folders |
| Separate dev judge audit | 20 dev drafts | **Waived and replaced** on the owner's direction (`decisions.md`, 2026-11-27). Not performed. The judge was checked against blind human labels on every judged draft | Nothing | private `finder_evaluation/audits/judge_audit.md`, kept unchanged |
| Remaining annotation cohort | 53 unadjudicated expansion drafts and the 15-draft miss supplement | Optional, as time allows. Brings the reference toward the card's 100 natural errors | Nothing now | `data/labels/rq6/expansion.md`, `miss_supplement.md` |

The private files sit in the team's T5 intake directory, next to the frozen human reference. Copy a response CSV, fill in the copy and save it under a new name that includes your name. Don't overwrite the blank file.

No other review blocks the judge-supervised router. The train arithmetic flags were the only review that blocked a fit, and they are done.

## Judge train-label audit

The judge labeled the train drafts that teach the router. For each of the 20 drafts, read the question and the numbered lines, then the line the judge calls the first wrong one. Mark `accept` if it is the first wrong line, `reject` if an earlier line is already wrong or this line is right, or `unsure`. Give a short reason for every row. The packet shows no dev data and no router result. When it is complete, an agent checks it with

    python scripts/t5_judge_audit.py check --responses <your completed csv> --reviewer "<your name>" \
      --out results/rq6_router_train/judge_train_audit.json

## Checker audit

For each flagged equation, classify it as a real arithmetic error, a parsing artifact, defensible rounding or uncertain. If it is real, say whether it is the first substantive error or a later one. The packet instructions give the exact column values. The train review already shows how often parsing artifacts occur: 15 of 39 train flags were not errors.

## Second-person check

Rerun or spot-check the commands in the T5 card's checks section and compare the printed counts with the card and the PR. Record who checked and what, in the PR.
