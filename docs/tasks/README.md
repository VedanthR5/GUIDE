# Task cards

One card per experiment. An agent or person picks the next `todo` card whose dependencies are `done`, sets it to `in progress` in a PR, runs the command, checks every acceptance check, and opens a PR with the outputs and a filled-in AI-use box.

Card template:

```
# <ID> <title>
RQ: <RQ ids>          Status: todo | in progress | done
Depends on: <card ids>
Command: <exact command>
Outputs: <files under cache/ or results/>
Acceptance checks: <list>
Compute estimate: <GPU type, hours>
Feeds: <paper table/figure>
```

Scope follows `docs/research_questions.md` and `decisions.md` (2026-11-19). Core cards are scheduled. Stretch cards are kept but not written until the core is done or the team decides otherwise.

| Stage | Card | Answers | Scope | Status |
|---|---|---|---|---|
| 0 Plumbing | [T0-smoke](T0-smoke.md), [T0b-stop-and-score](T0b-stop-and-score.md) | everything | Core | done |
| 1 Baselines | [T1-baselines](T1-baselines.md) | RQ1 (GSM8K half) | Core | done |
| 2 Masking rules | [T2-masking](T2-masking.md) | RQ2, RQ3, RQ7 | Core | exploratory runs complete. Paired confirmation complete on the remaining development drafts ([PR 21](https://github.com/VedanthR5/GUIDE/pull/21)) |
| 3 Code | [T3-code](T3-code.md) | RQ1 (code half), RQ4, RQ2 on code | Core, with focused follow-up | done. T3-B extraction v3 controls, [T3-C comparisons](../../results/t3c_comparison/report.md) and the [T3-D exact-count comparison](../../results/t3d_mbpp_test/report.md) are complete and independently replayed. The code direction is closed (`decisions.md`, 2026-11-29). Approved for manuscript use |
| 4 Selection | T4-selection (not written) | RQ5 | Stretch | not started |
| 5 Finding mistakes | [T5-finding](T5-finding.md), [T5-draft-gates](T5-draft-gates.md) | RQ6 (checker, labels, judge, router, masking by finder, draft gates) | Core | finder comparison, protocol and judge-supervised routers, ProcessBench check and finder-guided refinement done on dev and reproduced automatically ([PR #33](https://github.com/VedanthR5/GUIDE/pull/33)). Checker audit deferred. [Held-out confirmation](../../results/rq6_refine_test_judge_d9a835d5d7ab_delta/report.md) completed on Delta and independently verified. Manuscript inclusion pending team review. Draft gates, line routers, the S=8 vote and Soft hints on the 500 router drafts are complete on dev and test and independently replayed ([T5-draft-gates](T5-draft-gates.md), [test results](../../results/t5g_test_eval/report.md)). The GRU gate matched full SpecRef with fewer breaks, and line plus tail beat exact-count entropy for all three line routers. Pending team review |
| 6 Masking by score source | T6-score-masking (not written) | RQ10 grid | Stretch (finder-guided masking is in T5) | not started |
| 7 Finding vs fixing | [T7-finding-fixing](T7-finding-fixing.md) | RQ9 | Core | reviewed development experiment complete ([PR #25](https://github.com/VedanthR5/GUIDE/pull/25)). Saved-mask coverage, conditional repair and exclusion accounting exported. Independent predictive validation remains outstanding |
| 8 Latent editor | T8-latent-editor (not written) | RQ8 | Stretch | not started |
| 9 Reports | [T9-midway-report](T9-midway-report.md) | all | Core | todo |
