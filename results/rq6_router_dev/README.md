# RQ6 learned router on the frozen human reference (dev)

A cheap router trained on Phi-2 line features finds about one first error in four at a 10% fire rate, and about one in two as a ranking. That is better than entropy or the checker, but far below the LLM judge it was meant to imitate. Training on the judge's labels instead of verified arithmetic flags, adding Phi-2 hidden states, and growing the training set from 200 to 500 drafts made no detectable difference.

All routers are L2 logistic regressions fitted on GSM8K train drafts only. "Exact" means the router's first flagged line is the first wrong line in the adjudicated human labels, on the 43 drafts with a localized error. Cutoffs were fixed on 207 correct-answer dev drafts outside every human packet, using no human label, and committed before evaluation.

| Finder | Exact at 10% cutoff | Exact at 25% cutoff | Exact as top-1 | Fires on clean drafts at 10% |
|---|---|---|---|---|
| Arithmetic checker | 5 of 43 | | | 0 of 20 |
| Entropy | 3 of 43 | 2 of 43 | 6 of 43 | 1 of 20 |
| Router, arithmetic labels, 200 drafts (hidden + checker) | 9 of 43 | 9 of 43 | 21 of 43 | 1 of 20 |
| Router, judge labels, 200 drafts (hidden + checker) | 9 of 43 | 15 of 43 | 16 of 43 | 2 of 20 |
| Router, judge labels, 500 drafts (hidden + checker) | 11 of 43 | 16 of 43 | 20 of 43 | 2 of 20 |
| LLM judge (64 pilot drafts only) | 33 of 34 | | | 1 of 16 |

Numbers come from [summary_arithmetic.json](summary_arithmetic.json), [summary_judge.json](summary_judge.json) and [paired_routers.json](paired_routers.json). Every variant and stratum is in those files.

- **Supervision.** Judge labels give 89 positive lines in 78 of the 200 train drafts, 54 of them non-arithmetic. Verified arithmetic flags give 24 positives in 23 drafts ([label_yield.json](../rq6_router_train/label_yield.json)). The extra and more varied labels did not produce a detectably better router on 43 errors. At the 10% cutoff the two label sources disagree on at most 6 drafts per variant (exact McNemar p at least 0.5).
- **Hidden states.** Adding PCA-reduced middle-layer hidden states to the token features gave no detectable gain in any of the 18 pre-registered comparisons (every exact McNemar p above 0.14). The largest gap was 9 against 3 discordant drafts at top-1 for the 500-draft judge router.
- **Training size.** The 500-draft judge routers did not differ detectably from the 200-draft ones on the reference. On held-out train folds the gain was at most 2.5 points of exact top-1, below the 5-point rule fixed in advance for drafting toward 1,000 ([learning_curve.json](../rq6_router_train/learning_curve.json)). No further drafts were made.
- **What the router does add.** Against an entropy-only router fitted the same way, the full router finds clearly more first errors (for the 500-draft judge router, 9 against 1 discordant drafts at 10%, p = 0.02, and 16 against 3 at top-1, p = 0.004).
- **Cost.** Scoring all 500 dev drafts takes 0.1 to 0.2 seconds on a laptop CPU, under half a millisecond per draft, once the Phi-2 drafting pass has produced the features ([latency.json](latency.json)). The judge takes about 2.5 seconds and about 870 tokens per draft through the API.

## Limits

- 43 localized errors cannot separate differences of a few drafts. "No detectable difference" here means that, not that the routers are equal.
- Cross-validation chose the smallest penalty in the pre-registered grid (0.01) for every fit, so a weaker penalty might fit better.
- The judge's train labels were not audited by hand. Its first-line precision is 32 of 42 on the human reference with the same API transport and 172 of 206 on ProcessBench, so roughly one positive label in five may be wrong. That can contribute to the null result against arithmetic labels, but cannot create a false gain (`decisions.md`, 2026-11-27).
- The router variant used for refinement was chosen on train folds only, after the reference results above were seen.
