# RQ6 external check on ProcessBench GSM8K

The LLM judge holds up on independent labels. It found the exact first wrong step in 172 of 207 erroneous solutions (83%) and flagged only 6 of 193 correct ones, an F1 of 0.89 ([summary_llm_judge.json](summary_llm_judge.json)). The ProcessBench paper reports GSM8K F1 of 0.79 for GPT-4o-0806, 0.88 for QwQ-32B-Preview and 0.93 for o1-mini (Zheng et al., 2024, Table 3). Our prompt and line format differ from theirs, so that is a rough reference, not a head-to-head comparison. The benchmark has been public since December 2024, so the judge model may have seen it.

On the same 207 erroneous solutions, the judge found the exact step where the best router's top line did not in 93, and the reverse happened in 10 (exact McNemar p below 0.001). Against entropy's top line it is 122 against 6, and against the checker 157 against 1. The judge ran through the OpenAI API with the frozen prompt and schema: 400 calls, 338,562 input and 49,437 output tokens ([receipt](judge_receipt.json)). One solution was called unlocalizable and counts as no flag.

Routers trained on Phi-2's own drafts do not carry their cutoffs over to solutions written by other models. At the frozen dev cutoffs, every router that uses more than entropy flags nearly all 193 correct ProcessBench solutions. As a ranking, the routers still beat entropy: the best router's top line is the labeled first wrong step in 89 of 207 erroneous solutions, against 56 for entropy's top line.

[ProcessBench](https://huggingface.co/datasets/Qwen/ProcessBench) (Apache-2.0) labels the first wrong step of 400 GSM8K solutions by other models, or marks them all correct. Phi-2 read each solution once after the T1 prompt, with the frozen 4-bit snapshot `810d367`, in one L40S pass of 140 seconds ($0.08, [feature_receipt.json](feature_receipt.json)). Steps are joined one per line. The checker can split a step into sentences, so a finder's decision is the step that holds its first flagged line. Following the benchmark, a finder scores on an erroneous solution when that step is the labeled one, and on a correct solution when it flags nothing.

| Finder | Erroneous: exact first step | Correct: no flag | F1 |
|---|---|---|---|
| **LLM judge** | **172 of 207** | **187 of 193** | **0.89** |
| Arithmetic checker | 16 of 207 | 187 of 193 | 0.14 |
| Entropy, 10% dev cutoff | 25 of 207 | 164 of 193 | 0.21 |
| Entropy, 25% dev cutoff | 40 of 207 | 124 of 193 | 0.30 |
| Entropy-only router, judge labels, 500 drafts, 10% | 29 of 207 | 161 of 193 | 0.24 |
| Router, judge labels, 500 drafts (hidden + checker), 10% | 69 of 207 | 9 of 193 | 0.08 |
| Entropy, top line (always fires) | 56 of 207 | 0 of 193 | 0 |
| Router, judge labels, 500 drafts (hidden + checker), top line | 89 of 207 | 0 of 193 | 0 |

Numbers come from [summary_arithmetic.json](summary_arithmetic.json) and [summary_judge.json](summary_judge.json), built by `scripts/t5_processbench.py evaluate`. Every variant is in those files.

- **Why the cutoffs break.** Phi-2 finds other models' text far less likely than its own. The lowest token log-probability per line averages -5.5 on ProcessBench and -0.7 on Phi-2's dev drafts, about ten training standard deviations. Every router weights that feature, so its scores saturate. Entropy moves much less.
- **What transfers.** The ranking. Recalibrating on ProcessBench would fix the cutoffs, but that would tune on the evaluation set, so it was not done.
- **What this says about the router.** The teacher is strong on independent data, so the router's weakness is not bad training labels. Phi-2's line features do not carry enough of what the judge sees.
