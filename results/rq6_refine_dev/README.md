# RQ6 finder-guided refinement on the shared dev 100

Letting the LLM judge choose where LLaDA starts rewriting, and hiding everything from that line to the end, repaired as many drafts as full SpecRef and broke far fewer. On the 100 shared dev drafts, judge line plus tail fixed 19 of 48 wrong drafts and broke 1 of 52 right ones while hiding 27% of tokens. SpecRef fixed 19 and broke 6 while hiding 87%. Entropy at the same per-draft token count fixed 4. The trained router chose much worse starting lines than the judge.

Same frozen Phi-2 drafts, LLaDA revision `08b83a6`, greedy S = 64, `gsm8k-v3` scorer and selective-math arena as the T2 SpecRef baseline and T7. A finder that flags nothing leaves the draft as written, and that counts in F and B. Two drafts are empty and are never edited.

| Policy | Accuracy | Fixes (of 48 wrong) | Breaks (of 52 right) | Mean masked share | Drafts edited |
|---|---|---|---|---|---|
| No edit | 52% | 0 | 0 | 0 | 0 |
| **Judge line plus tail** | **70%** | **19** | **1** | 0.27 | 41 |
| Entropy at the same count per draft | 54% | 4 | 2 | 0.27 | 41 |
| Finder-free suffix at the same mean share | 61% | 12 | 3 | 0.27 | 98 |
| Judge line plus numeric trace | 58% | 6 | 0 | 0.11 | 41 |
| Entropy at the trace's count | 51% | 0 | 1 | 0.11 | 41 |
| Router line plus tail | 59% | 9 | 2 | 0.18 | 31 |
| Entropy at the router tail's count | 53% | 2 | 1 | 0.18 | 31 |
| Full SpecRef (T2 run) | 65% | 19 | 6 | 0.87 | 98 |

Numbers come from [the judge run's metrics](../rq6_refine_judge_cb969a7c1efe/metrics.json), [the router run's metrics](../rq6_refine_router_cb9d6d43cb73/metrics.json) and [the CPU gate](judge_gate_specref.json). The plans, with every mask, were committed before launch ([judge](plan_judge.json), [router](plan_router.json)).

Paired comparisons on the same 100 drafts (exact McNemar on final correctness, paired bootstrap 95% interval for the accuracy difference):

| Question | Comparison | Discordant drafts | Accuracy difference | p |
|---|---|---|---|---|
| Where to edit | judge tail against entropy, same count | 17 against 1 | +16 points (9 to 24) | 0.0001 |
| Whether to edit | judge tail against finder-free suffix | 12 against 3 | +9 points (2 to 16) | 0.04 |
| How much to rewrite | judge tail against judge trace | 13 against 1 | +12 points (6 to 19) | 0.002 |
| Against the baseline | judge tail against full SpecRef | 12 against 7 | +5 points (-3 to 13) | 0.36 |
| Router as finder | router tail against entropy, same count | 8 against 2 | +6 points (0 to 12) | 0.11 |

- **Where.** At an identical token count on the same drafts, hiding the judge's line and everything after it beats hiding the highest-entropy tokens by a wide margin. This is T7's oracle result (first error plus dependents fixed 11 of 31, entropy 1 of 31) reproduced with an automatic finder and on every draft, right and wrong.
- **Whether.** A suffix that hides the last 27% of every draft, with no finder, already fixes 12. Restricting edits to the 41 drafts the judge flags and starting at its line adds 7 fixes and removes 2 breaks. The CPU replay of the saved SpecRef edits points the same way: editing only judge-flagged drafts keeps 18 of SpecRef's 19 fixes and cuts breaks from 6 to 1 (69% against 65%, p = 0.22).
- **How much.** The numeric dependency trace misses dependence written in words, so line plus trace hides too little and fixes 6. Hiding the whole tail is the better default.
- **T7's follow-up, answered on CPU.** On T7's 31 oracle drafts, the judge's first line equals the human first line in 30, so its tail mask is exactly the human line plus tail. That fixed 18 of the 31, against 11 for T7's human line plus reader-marked dependents (7 against 0 discordant drafts, p = 0.02). The tail hides more (58% against 40% of tokens), but entropy at the tail's count fixed only 3, so the gain is not just budget. Hiding everything after the error beats a precise dependency set ([oracle_tail_proxy.json](oracle_tail_proxy.json)).
- **Router.** The router flags 31 drafts at its frozen 10% cutoff, often at the wrong line (11 of 43 exact on the human reference). Its tail edits help less and the gain over entropy is not detectable on 100 drafts.

## Cost

| Run | L40S seconds | Forward passes | USD |
|---|---|---|---|
| Judge arms (262 masks) | 678 | 12,799 | 0.37 |
| Router arms (124 masks) | 355 | 6,182 | 0.19 |

The judge itself cost about 870 API tokens and 2.5 seconds per draft. The router costs under half a millisecond per draft on a CPU once Phi-2's drafting pass has produced its features.

## Limits

- One dev cohort of 100 problems, final answers only. T7's blinded review found that a fixed final answer does not always mean repaired reasoning, and no reasoning review was done here.
- 64 of the 100 drafts are the pilot drafts on which the judge was first compared with human labels. Nothing was tuned on them, but the judge's accuracy there is known. Those 64 use the frozen Codex judge and the other 36 the same judge through the API ([transport check](../rq6_judge_pilot_dev/api_transport_reference.json)).
- The suffix share was set to the judge tail's mean share on these same drafts. That uses only the judge's flags and token counts, no outcome.
- `results/index.csv` lists both runs with `score: judge` because they share `configs/t5_refine_dev.yaml`. The plan files name the finder.
- Not final. Every number here was reproduced by `scripts/t5_reproduce.py` ([verification.json](../rq6_verification.json)). That replaces the second-person check for T5. No human numerical review was performed.
