# T5 human reviews: one handoff

Label provenance for the five independent returns and the adjudication is confirmed by the team (owner confirmation on [PR 33](https://github.com/VedanthR5/GUIDE/pull/33), 2026-11-27). Keep every review and annotation record as it is. Never edit the frozen reference, the locked returns or another reviewer's file.

No human review is outstanding for T5. The team chose to minimize manual verification (`decisions.md`, 2026-11-27, T5 exception to protocol rule 8). Completed reviews are kept as recorded. Deferred and replaced reviews are not marked as performed.

| Review | Size | Status | Record |
|---|---|---|---|
| Blind first-error labels, adjudication and second-reader overlap | 79 adjudicated dev drafts, 30 overlap | **Done** (PR 25) | private frozen reference |
| Train arithmetic flags | 39 flags in 36 train drafts | **Done** (Vedanth Ramanathan, commit f9f33ee). 24 confirmed, 15 rejected as parsing artifacts or correct rounding | [responses](../../data/labels/rq6_train/arithmetic_review_responses.csv), [ingested](../../data/labels/rq6_train/arithmetic_verified.jsonl) |
| Second-person numerical check | every T5 number | **Replaced** by independent automated reproduction. No human numerical review was performed | [verification.json](../../results/rq6_verification.json) |
| Judge train-label audit | 20 train drafts | **Not required, replaced** by measured first-line precision on the human reference (33 of 40 and 32 of 42) and ProcessBench (172 of 206). Not performed | packet kept unchanged in `data/labels/rq6_train/judge_train_audit.md` |
| Separate dev judge audit | 20 dev drafts | **Waived and replaced** by the blind comparison on every judged draft. Not performed | private `finder_evaluation/audits/judge_audit.md`, kept unchanged |
| Checker audit (T5 step 1) | 20 dev drafts, 24 flags | **Deferred.** Not performed. The step 1 acceptance check stays open | private `finder_evaluation/audits/checker_audit.md`, kept unchanged |
| Remaining annotation cohort | 53 unadjudicated expansion drafts and the 15-draft miss supplement | **Deferred.** Their judge predictions are sealed | `data/labels/rq6/expansion.md`, `miss_supplement.md` |

The private files sit in the team's T5 intake directory, next to the frozen human reference. If a deferred review is picked up later, copy its response CSV, fill in the copy and save it under a new name that includes your name. Don't overwrite the blank file.
