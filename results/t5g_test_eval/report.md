# T5 draft gates: test results

Written by `python -m t5_gates.cli report --set test` from `summary.json` (frozen.json SHA-256 `bf55f63e0764`). Protocol: [T5-draft-gates](../../docs/tasks/T5-draft-gates.md).

### Test

1,319 problems. Phi-2's drafts get 623 right (47.2%). Wins and losses count problems one setup gets right and its comparison gets wrong, and the reverse. p is a two-sided exact McNemar test. Intervals are paired problem-bootstrap 95% intervals (2,000 resamples, seed 10423). Masked share counts unedited drafts as 0.

**Gates, votes and Soft hints against full SpecRef S=64**

| Setup | Correct (of 1,319) | Accuracy | Fixes (of 696) | Breaks (of 623) | Share edited | Masked share | Compared with | Wins / losses | p | Difference, points (95% interval) |
|---|---|---|---|---|---|---|---|---|---|---|
| S=8 vote (exploratory) | 755 | 57.2% | 206 | 74 | 1.00 |  | SpecRef S=64 | 38 / 8 | < 0.001 | +2.3 (+1.3 to +3.3) |
| GRU gate + vote (exploratory) | 746 | 56.6% | 174 | 51 | 0.67 |  | SpecRef S=64 | 61 / 40 | 0.046 | +1.6 (+0.2 to +3.1) |
| Logistic regression gate at break-even | 743 | 56.3% | 194 | 74 | 0.76 | 0.65 | SpecRef S=64 | 38 / 20 | 0.025 | +1.4 (+0.2 to +2.5) |
| Transformer gate at break-even | 735 | 55.7% | 181 | 69 | 0.66 | 0.56 | SpecRef S=64 | 43 / 33 | 0.30 | +0.8 (-0.5 to +2.0) |
| GRU gate at break-even (primary) | 732 | 55.5% | 177 | 68 | 0.67 | 0.57 | SpecRef S=64 | 44 / 37 | 0.51 | +0.5 (-0.8 to +1.9) |
| Trees gate at break-even | 729 | 55.3% | 179 | 73 | 0.68 | 0.58 | SpecRef S=64 | 39 / 35 | 0.73 | +0.3 (-0.9 to +1.7) |
| Entropy gate at the GRU gate's count | 719 | 54.5% | 164 | 68 | 0.67 | 0.60 | SpecRef S=64 | 44 / 50 | 0.61 | -0.5 (-1.9 to +1.0) |
| GRU gate at 0.5 | 716 | 54.3% | 136 | 43 | 0.49 | 0.41 | SpecRef S=64 | 69 / 78 | 0.51 | -0.7 (-2.4 to +1.2) |
| Current router as a gate | 714 | 54.1% | 140 | 49 | 0.46 | 0.42 | SpecRef S=64 | 63 / 74 | 0.39 | -0.8 (-2.5 to +0.8) |
| Trees gate at 0.5 | 713 | 54.1% | 133 | 43 | 0.47 | 0.40 | SpecRef S=64 | 69 / 81 | 0.37 | -0.9 (-2.7 to +0.9) |
| Transformer gate at 0.5 | 711 | 53.9% | 137 | 49 | 0.49 | 0.41 | SpecRef S=64 | 63 / 77 | 0.27 | -1.1 (-2.7 to +0.7) |
| Logistic regression gate at 0.5 | 705 | 53.4% | 121 | 39 | 0.41 | 0.35 | SpecRef S=64 | 73 / 93 | 0.14 | -1.5 (-3.3 to +0.5) |

**Line plus tail against exact-count entropy on the same drafts and per-draft counts**

| Setup | Correct (of 1,319) | Accuracy | Fixes (of 696) | Breaks (of 623) | Share edited | Masked share | Compared with | Wins / losses | p | Difference, points (95% interval) |
|---|---|---|---|---|---|---|---|---|---|---|
| Line plus tail, current router | 736 | 55.8% | 159 | 46 | 0.46 | 0.29 | Exact-count entropy for the current router | 131 / 57 | < 0.001 | +5.6 (+3.6 to +7.6) |
| Exact-count entropy for the current router | 662 | 50.2% | 58 | 19 | 0.46 | 0.29 |  |  |  |  |
| Line plus tail, GRU line router | 729 | 55.3% | 148 | 42 | 0.45 | 0.28 | Exact-count entropy for the GRU line router | 130 / 56 | < 0.001 | +5.6 (+3.6 to +7.6) |
| Exact-count entropy for the GRU line router | 655 | 49.7% | 50 | 18 | 0.45 | 0.28 |  |  |  |  |
| Line plus tail, transformer line router | 730 | 55.3% | 156 | 49 | 0.47 | 0.30 | Exact-count entropy for the transformer line router | 129 / 63 | < 0.001 | +5.0 (+3.0 to +6.9) |
| Exact-count entropy for the transformer line router | 664 | 50.3% | 61 | 20 | 0.47 | 0.30 |  |  |  |  |

Line plus tail beside full SpecRef S=64 (a reference, not a matched comparison):

| Setup | Correct (of 1,319) | Accuracy | Fixes (of 696) | Breaks (of 623) | Share edited | Masked share | Compared with | Wins / losses | p | Difference, points (95% interval) |
|---|---|---|---|---|---|---|---|---|---|---|
| Line plus tail, current router | 736 | 55.8% | 159 | 46 | 0.46 | 0.29 | SpecRef S=64 | 158 / 147 | 0.57 | +0.8 (-1.7 to +3.5) |
| Line plus tail, GRU line router | 729 | 55.3% | 148 | 42 | 0.45 | 0.28 | SpecRef S=64 | 154 / 150 | 0.86 | +0.3 (-2.4 to +2.8) |
| Line plus tail, transformer line router | 730 | 55.3% | 156 | 49 | 0.47 | 0.30 | SpecRef S=64 | 150 / 145 | 0.82 | +0.4 (-2.1 to +3.0) |

**Baselines and controls**

| Setup | Correct (of 1,319) | Accuracy | Fixes (of 696) | Breaks (of 623) | Share edited | Masked share | Compared with | Wins / losses | p | Difference, points (95% interval) |
|---|---|---|---|---|---|---|---|---|---|---|
| SpecRef S=64 | 725 | 55.0% | 214 | 112 | 1.00 | 0.86 |  |  |  |  |
| SpecRef S=8 | 617 | 46.8% | 149 | 155 | 1.00 | 0.86 | SpecRef S=64 | 72 / 180 | < 0.001 | -8.2 (-10.3 to -5.8) |
| Phi-2 draft | 623 | 47.2% | 0 | 0 | 0.00 | 0.00 | SpecRef S=64 | 112 / 214 | < 0.001 | -7.7 (-10.4 to -5.1) |
| Perfect gate (ceiling) | 837 | 63.5% | 214 | 0 | 0.53 | 0.44 | SpecRef S=64 | 112 / 0 | < 0.001 | +8.5 (+7.0 to +10.2) |

Random gate editing the GRU gate's 884 drafts: mean 691.5 correct over 10,000 draws. Draws at or above the GRU gate's 732: 0 of 10,000.

**Gate accuracy against share of drafts edited** (descriptive, correct out of 1,319; 100% is full SpecRef)

| Share of drafts edited | Logistic regression | Trees | GRU | Transformer |
|---|---|---|---|---|
| 10% | 645 | 649 | 648 | 648 |
| 20% | 667 | 668 | 672 | 665 |
| 30% | 686 | 687 | 697 | 681 |
| 40% | 702 | 709 | 712 | 704 |
| 50% | 718 | 711 | 719 | 714 |
| 60% | 728 | 731 | 728 | 725 |
| 70% | 740 | 728 | 740 | 738 |
| 80% | 741 | 729 | 737 | 740 |
| 90% | 729 | 730 | 731 | 731 |
| 100% | 725 | 725 | 725 | 725 |

### Compute

From `docs/compute_log_t5_gates_modal.csv`, one row per launch. The ledger prices GPU time only, so CPU runs show $0.

| Run | Hardware | Seconds | GPU-hours | Estimated cost |
|---|---|---|---|---|
| `t5g_assets` | cpu | 381.7 | 0.11 | $0.00 |
| `t5g_features_train` | L40S | 70.1 | 0.02 | $0.04 |
| `t5g_features_dev` | L40S | 78.9 | 0.02 | $0.04 |
| `t5g_features_test` | L40S | 181.4 | 0.05 | $0.10 |
| `t5g_mask_check` | cpu | 19.8 | 0.01 | $0.00 |
| `t5g_fit` | L40S | 232.8 | 0.06 | $0.13 |
| `t5g_specref_train500` | L40S | 1,474.3 | 0.41 | $0.80 |
| `t5g_linetail_plan_dev500` | cpu | 3.0 | 0.00 | $0.00 |
| `t5g_specref_s8_dev500` | L40S | 267.0 | 0.07 | $0.14 |
| `t5g_specref_dev400` | L40S | 1,053.3 | 0.29 | $0.57 |
| `t5g_soft_hint20_dev400` | L40S | 1,363.5 | 0.38 | $0.74 |
| `t5g_linetail_plan_dev500` | cpu | 15.8 | 0.00 | $0.00 |
| `t5g_soft_hint50_dev400` | L40S | 1,338.7 | 0.37 | $0.73 |
| `t5g_linetail_dev500` | L40S | 1,954.8 | 0.54 | $1.06 |
| `t5g_predict_test` | L40S | 19.0 | 0.01 | $0.01 |
| `t5g_linetail_plan_test1319` | cpu | 12.7 | 0.00 | $0.00 |
| `t5g_specref_pin_test100` | L40S | 302.1 | 0.08 | $0.16 |
| `t5g_linetail_test1319` | L40S | 5,138.8 | 1.43 | $2.78 |
| **All T5 draft-gates runs** | | 13,907.7 | 3.74 | $7.30 |
