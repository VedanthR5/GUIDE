# GSM8K test confirmation

At the same hidden-token count on each edited draft, judge suffix reached 62.3% accuracy versus 51.6% for entropy. Judge suffix fixed 225 wrong drafts and broke 26 correct drafts, versus 73 fixes and 15 breaks for entropy.

Gating the saved SpecRef edits with the judge raised accuracy from 55.0% to 59.7%. The gate retained 190 of SpecRef's 214 fixes and reduced breaks from 112 to 25.

The comparison covers all 1,319 original test drafts. Each policy uses the same Phi-2 draft and final-answer scorer. A fix is a correct final answer among initially wrong drafts. A break is a wrong final answer among initially correct drafts.

| Policy | Accuracy | Fixes | Breaks | Masked share | Mask applied | LLaDA passes | LLaDA seconds per draft |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Unedited Phi-2 | 47.2% | 0/696 (0.0%) | 0/623 (0.0%) | 0.00 | 0.0% | 0 | 0.0 |
| Full SpecRef | 55.0% | 214/696 (30.7%) | 112/623 (18.0%) | 0.86 | 96.5% | 81,372 | 2.6 |
| Judge-gated SpecRef | 59.7% | 190/696 (27.3%) | 25/623 (4.0%) | 0.44 | 48.6% | 40,997 | 1.4 |
| Judge suffix | 62.3% | 225/696 (32.3%) | 26/623 (4.2%) | 0.31 | 48.6% | 37,680 | 1.2 |
| Exact-count entropy | 51.6% | 73/696 (10.5%) | 15/623 (2.4%) | 0.31 | 48.6% | 37,680 | 1.2 |
| Finder-free suffix | 55.2% | 133/696 (19.1%) | 28/623 (4.5%) | 0.27 | 96.5% | 60,582 | 1.8 |

Differences below are in percentage points, first policy minus second. Intervals are paired 95% problem-bootstrap intervals and p-values are unadjusted two-sided exact McNemar tests.

| Comparison | Accuracy difference | Fix-rate difference | Break-rate difference |
| --- | ---: | ---: | ---: |
| Judge suffix vs Exact-count entropy (primary) | +10.7 [+8.6, +12.9], p = 1.49e-21 | +21.8 [+18.1, +25.7], p = 1.98e-27 | +1.8 [+0.5, +3.0], p = 0.0127 |
| Judge-gated SpecRef vs Full SpecRef | +4.8 [+3.3, +6.3], p = 1.42e-09 | -3.4 [-4.9, -2.2], p = 1.19e-07 | -14.0 [-16.9, -11.2], p = 1.29e-26 |
| Judge suffix vs Judge-gated SpecRef | +2.6 [+0.6, +4.5], p = 0.0142 | +5.0 [+1.4, +8.6], p = 0.00755 | +0.2 [-1.1, +1.6], p = 1 |
| Judge suffix vs Finder-free suffix | +7.1 [+4.9, +9.4], p = 2.28e-09 | +13.2 [+9.2, +17.2], p = 1.13e-10 | -0.3 [-2.4, +1.6], p = 0.878 |
| Judge suffix vs Full SpecRef | +7.4 [+4.8, +9.9], p = 1.52e-08 | +1.6 [-2.3, +5.6], p = 0.465 | -13.8 [-16.9, -10.9], p = 8.74e-19 |
| Judge suffix vs Unedited Phi-2 | +15.1 [+13.0, +17.2], p = 9.97e-41 | +32.3 [+29.2, +35.6], p = 3.71e-68 | +4.2 [+2.7, +5.8], p = 2.98e-08 |

The primary comparison holds the edited drafts and the hidden-token count on each draft fixed, which isolates the effect of placement. Judge-gated and full SpecRef apply identical saved edits to the drafts they both edit, which isolates selection. The finder-free suffix uses the development budget. Its realized test share may differ from the judge's share. The judge evaluated drafts without answer keys or scoring outcomes.

Judge dispositions were 609 no error flagged, 641 localized, 23 unlocalizable, 46 empty. The judge policies left 678 drafts unchanged. Mean latency across 1,273 timed requests was 2.4 seconds. The Delta A100 jobs used 1.75 GPU-hours in total. The final evaluation contains 135,699 forward passes after mask deduplication.

The completed run used 3.50 Delta allocation service units. The API and failed Modal attempt cost an estimated $3.43 in total ($1.71 API and $1.72 Modal). Per-policy LLaDA time includes reused SpecRef work where applicable. The incremental total excludes historical draft generation and saved SpecRef inference.

The three new policies share a Delta A100 runtime. The saved SpecRef reference ran on an L40S, so comparisons involving that reference span GPU types. The held-out endpoint is final-answer correctness. Human reasoning repair was assessed separately in the development oracle study.
