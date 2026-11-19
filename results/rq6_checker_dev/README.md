# Arithmetic checker on frozen GSM8K development drafts

The checker flagged 62 of 247 drafts scored wrong by `gsm8k-v3` (25.1%) and 14 of 253 drafts scored correct (5.5%). On the shared pilot it flagged 11 of 48 wrong and 3 of 52 correct. These are draft-level flag rates conditioned on the answer scorer. Error-location catch rates and false alarms require independent judgments about how each draft reasons.

| V3 draft answer | Drafts | At least one recomputed equation | At least one flag | Multiple flagged lines | At least one checker-dependent line |
|---|---:|---:|---:|---:|---:|
| Wrong | 247 | 141 | 62 | 12 | 46 |
| Correct | 253 | 181 | 14 | 1 | 3 |

The checker flagged 85 equations across 78 lines in scorer-wrong drafts and 15 equations across 15 lines in scorer-correct drafts. It recomputed 897 equations and recognized 10 additional equations it could not evaluate. A wrong equation can sit after an earlier reasoning mistake. A correct answer can still contain a wrong step. The checker also ignores relationships stated only in prose and its dependency tracking uses repeated numeric values. A missed or repeated number is too weak to verify a line. Among scorer-wrong drafts, 23 had no extracted answer. Human review will distinguish incomplete reasoning from answer-extraction mismatches.

Codex inspected examples of the checker behavior before packet generation. These examples document parser behavior and do not supply human labels:

- `gsm8k-dev-167`, `L015`, contains a flagged incorrect sum. Earlier lines separately reason about adding filming costs, so the arithmetic flag alone cannot establish the first wrong step.
- `gsm8k-dev-128`, `L007`, has a correct computation of `2 + 1` despite the question specifying two beds with two places each. The checker has no flag.
- `gsm8k-dev-756`, `L001`, has the chain `37 + (1/2) * 28 = 37 + 14 = 51`. The parser takes the leading `37` after the first equals sign as the complete result and flags it, despite the equal expressions and correct conclusion. `gsm8k-dev-1073` has another such chain.
- `gsm8k-dev-329`, `L010`, flags `60 / 9 = 6.67` at the checker's tight tolerance. The earlier line also counts nine people where the draft names two buyers and eight friends. The final count happens to match the answer scorer.
- `gsm8k-dev-289`, `L009`, matches only `(26) + 12 = 212` from `8(26) + 12 = 212`, so the mismatch computed by the checker uses the wrong expression.
- `gsm8k-dev-4959` is the documented case where the frozen lexical scorer extracts one of two separate quantities, and human review accepted both stated quantities as answering the question. That prior answer review does not establish a natural-error label for this task. [T0b scoring decision](../../docs/decisions.md)

The [summary](summary.json) stores exact counts and source hashes. The [per-draft audit](draft_checks.jsonl) records flags, equations and dependency signatures. The checker was run on the full frozen draft. Applying the scorer's stop rules before running it changed no draft-level flags. The pilot IDs came from the committed shared-100 configuration, and this audit read no refined answers.

## Human checker review

A separate [20-draft checker review](checker_review_input.jsonl) includes ten flagged drafts in each answer-score cohort. Before opening that packet, reviewers should finish any overlapping blind first-error assignments. For each displayed equation flag, record its line ID, quoted expression and whether the underlying draft has a wrong computation, a parsing artifact, defensible rounding or a claim requiring further review. Read the original numbered text around the match before classifying chains, implied multiplication or units. Record separately whether a real arithmetic flag falls on the first substantive error or appears later. Report counts by score cohort with the selection described above. The human checker review and independent second-check of the census are pending.

## Reproduce

```sh
python scripts/t5_prepare.py --cache cache/gsm8k_dev_t1_frozen_v2_cap384/drafts.jsonl
```

The script checks the frozen cache hash, all dev and pilot IDs, the scorer code hash and each newly computed v3 reading against the committed T1 records. No GPU or model call is required.
