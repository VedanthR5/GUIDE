# T5 draft gates: dev results

Written by `python -m t5_gates.cli report --set dev` from `summary.json` (frozen.json SHA-256 `bf55f63e0764`). Protocol: [T5-draft-gates](../../docs/tasks/T5-draft-gates.md).

### Dev 400

400 problems. Phi-2's drafts get 201 right (50.2%). Wins and losses count problems one setup gets right and its comparison gets wrong, and the reverse. p is a two-sided exact McNemar test. Intervals are paired problem-bootstrap 95% intervals (2,000 resamples, seed 10423). Masked share counts unedited drafts as 0.

**Gates, votes and Soft hints against full SpecRef S=64**

| Setup | Correct (of 400) | Accuracy | Fixes (of 199) | Breaks (of 201) | Share edited | Masked share | Compared with | Wins / losses | p | Difference, points (95% interval) |
|---|---|---|---|---|---|---|---|---|---|---|
| GRU gate + vote | 259 | 64.8% | 66 | 8 | 0.64 |  | SpecRef S=64 | 15 / 7 | 0.13 | +2.0 (-0.2 to +4.5) |
| GRU gate at break-even (primary) | 258 | 64.5% | 66 | 9 | 0.64 | 0.55 | SpecRef S=64 | 14 / 7 | 0.19 | +1.8 (-0.5 to +4.0) |
| S=8 vote | 256 | 64.0% | 72 | 17 | 1.00 |  | SpecRef S=64 | 6 / 1 | 0.12 | +1.2 (0.0 to +2.5) |
| Logistic regression gate at break-even | 253 | 63.2% | 66 | 14 | 0.72 | 0.62 | SpecRef S=64 | 9 / 7 | 0.80 | +0.5 (-1.5 to +2.5) |
| Transformer gate at break-even | 252 | 63.0% | 65 | 14 | 0.64 | 0.55 | SpecRef S=64 | 9 / 8 | 1.00 | +0.2 (-1.8 to +2.2) |
| Trees gate at break-even | 251 | 62.7% | 61 | 11 | 0.64 | 0.54 | SpecRef S=64 | 12 / 12 | 1.00 | 0.0 (-2.5 to +2.5) |
| Transformer gate at 0.5 | 250 | 62.5% | 54 | 5 | 0.45 | 0.38 | SpecRef S=64 | 18 / 19 | 1.00 | -0.2 (-3.2 to +2.8) |
| GRU gate at 0.5 | 248 | 62.0% | 50 | 3 | 0.42 | 0.35 | SpecRef S=64 | 20 / 23 | 0.76 | -0.8 (-4.0 to +2.5) |
| Entropy gate at the GRU gate's count | 244 | 61.0% | 58 | 15 | 0.64 | 0.58 | SpecRef S=64 | 8 / 15 | 0.21 | -1.8 (-4.2 to +0.5) |
| Current router as a gate | 243 | 60.8% | 51 | 9 | 0.44 | 0.40 | SpecRef S=64 | 14 / 22 | 0.24 | -2.0 (-5.0 to +0.8) |
| Soft hint 20% | 243 | 60.8% | 63 | 21 | 1.00 | 0.69 | SpecRef S=64 | 21 / 29 | 0.32 | -2.0 (-5.5 to +1.5) |
| Trees gate at 0.5 | 241 | 60.2% | 47 | 7 | 0.46 | 0.39 | SpecRef S=64 | 16 / 26 | 0.16 | -2.5 (-5.8 to +0.8) |
| Logistic regression gate at 0.5 | 240 | 60.0% | 45 | 6 | 0.41 | 0.34 | SpecRef S=64 | 17 / 28 | 0.14 | -2.8 (-6.2 to +0.5) |
| Soft hint 50% | 219 | 54.8% | 19 | 1 | 1.00 | 0.43 | SpecRef S=64 | 30 / 62 | 0.001 | -8.0 (-12.8 to -3.2) |

**Line plus tail against exact-count entropy on the same drafts and per-draft counts**

| Setup | Correct (of 400) | Accuracy | Fixes (of 199) | Breaks (of 201) | Share edited | Masked share | Compared with | Wins / losses | p | Difference, points (95% interval) |
|---|---|---|---|---|---|---|---|---|---|---|
| Line plus tail, current router | 237 | 59.2% | 50 | 14 | 0.44 | 0.29 | Exact-count entropy for the current router | 41 / 28 | 0.15 | +3.2 (-0.8 to +7.2) |
| Exact-count entropy for the current router | 224 | 56.0% | 26 | 3 | 0.44 | 0.29 |  |  |  |  |
| Line plus tail, GRU line router | 232 | 58.0% | 45 | 14 | 0.41 | 0.26 | Exact-count entropy for the GRU line router | 37 / 22 | 0.067 | +3.8 (0.0 to +7.5) |
| Exact-count entropy for the GRU line router | 217 | 54.2% | 18 | 2 | 0.41 | 0.26 |  |  |  |  |
| Line plus tail, transformer line router | 234 | 58.5% | 47 | 14 | 0.45 | 0.29 | Exact-count entropy for the transformer line router | 37 / 27 | 0.26 | +2.5 (-1.2 to +6.5) |
| Exact-count entropy for the transformer line router | 224 | 56.0% | 26 | 3 | 0.45 | 0.29 |  |  |  |  |

Line plus tail beside full SpecRef S=64 (a reference, not a matched comparison):

| Setup | Correct (of 400) | Accuracy | Fixes (of 199) | Breaks (of 201) | Share edited | Masked share | Compared with | Wins / losses | p | Difference, points (95% interval) |
|---|---|---|---|---|---|---|---|---|---|---|
| Line plus tail, current router | 237 | 59.2% | 50 | 14 | 0.44 | 0.29 | SpecRef S=64 | 39 / 53 | 0.17 | -3.5 (-8.2 to +1.2) |
| Line plus tail, GRU line router | 232 | 58.0% | 45 | 14 | 0.41 | 0.26 | SpecRef S=64 | 35 / 54 | 0.056 | -4.8 (-9.5 to 0.0) |
| Line plus tail, transformer line router | 234 | 58.5% | 47 | 14 | 0.45 | 0.29 | SpecRef S=64 | 37 / 54 | 0.093 | -4.2 (-9.0 to +0.5) |

**Baselines and controls**

| Setup | Correct (of 400) | Accuracy | Fixes (of 199) | Breaks (of 201) | Share edited | Masked share | Compared with | Wins / losses | p | Difference, points (95% interval) |
|---|---|---|---|---|---|---|---|---|---|---|
| SpecRef S=64 | 251 | 62.7% | 73 | 23 | 1.00 | 0.86 |  |  |  |  |
| SpecRef S=8 | 196 | 49.0% | 45 | 50 | 1.00 | 0.86 | SpecRef S=64 | 15 / 70 | < 0.001 | -13.8 (-18.0 to -9.5) |
| Phi-2 draft | 201 | 50.2% | 0 | 0 | 0.00 | 0.00 | SpecRef S=64 | 23 / 73 | < 0.001 | -12.5 (-17.2 to -7.8) |
| Perfect gate (ceiling) | 274 | 68.5% | 73 | 0 | 0.50 | 0.42 | SpecRef S=64 | 23 / 0 | < 0.001 | +5.8 (+3.5 to +8.2) |

Random gate editing the GRU gate's 257 drafts: mean 233.1 correct over 10,000 draws. Draws at or above the GRU gate's 258: 0 of 10,000.

**Gate accuracy against share of drafts edited** (descriptive, correct out of 400; 100% is full SpecRef)

| Share of drafts edited | Logistic regression | Trees | GRU | Transformer |
|---|---|---|---|---|
| 10% | 213 | 210 | 217 | 215 |
| 20% | 222 | 222 | 231 | 225 |
| 30% | 231 | 232 | 240 | 234 |
| 40% | 239 | 239 | 246 | 244 |
| 50% | 248 | 245 | 253 | 252 |
| 60% | 252 | 247 | 259 | 251 |
| 70% | 253 | 247 | 256 | 253 |
| 80% | 254 | 251 | 257 | 255 |
| 90% | 254 | 254 | 257 | 256 |
| 100% | 251 | 251 | 251 | 251 |

**Soft hint detail**

| Level | Mean strength | Touched share | Forward passes per draft | Share of draft tokens changed |
|---|---|---|---|---|
| 20% | 0.69 | 0.86 | 61.7 | 0.59 |
| 50% | 0.43 | 0.86 | 61.7 | 0.04 |

### Dev 100 (descriptive side table)

100 problems. Phi-2's drafts get 52 right (52.0%). Wins and losses count problems one setup gets right and its comparison gets wrong, and the reverse. p is a two-sided exact McNemar test. Intervals are paired problem-bootstrap 95% intervals (2,000 resamples, seed 10423). Masked share counts unedited drafts as 0.

**Gates, votes and Soft hints against full SpecRef S=64**

| Setup | Correct (of 100) | Accuracy | Fixes (of 48) | Breaks (of 52) | Share edited | Masked share | Compared with | Wins / losses | p | Difference, points (95% interval) |
|---|---|---|---|---|---|---|---|---|---|---|
| S=8 vote | 66 | 66.0% | 19 | 5 | 1.00 |  | SpecRef S=64 | 1 / 0 | 1.00 | +1.0 (0.0 to +3.0) |
| Entropy gate at the GRU gate's count | 64 | 64.0% | 16 | 4 | 0.62 | 0.56 | SpecRef S=64 | 2 / 3 | 1.00 | -1.0 (-5.0 to +3.0) |
| Logistic regression gate at break-even | 64 | 64.0% | 17 | 5 | 0.68 | 0.60 | SpecRef S=64 | 1 / 2 | 1.00 | -1.0 (-5.0 to +2.0) |
| Current router as a gate | 64 | 64.0% | 16 | 4 | 0.44 | 0.40 | SpecRef S=64 | 2 / 3 | 1.00 | -1.0 (-6.0 to +3.0) |
| Trees gate at break-even | 64 | 64.0% | 17 | 5 | 0.68 | 0.60 | SpecRef S=64 | 1 / 2 | 1.00 | -1.0 (-5.0 to +2.0) |
| GRU gate at break-even (primary) | 63 | 63.0% | 15 | 4 | 0.62 | 0.55 | SpecRef S=64 | 2 / 4 | 0.69 | -2.0 (-7.0 to +2.0) |
| GRU gate + vote | 63 | 63.0% | 15 | 4 | 0.62 |  | SpecRef S=64 | 2 / 4 | 0.69 | -2.0 (-7.0 to +2.0) |
| Transformer gate at 0.5 | 63 | 63.0% | 13 | 2 | 0.43 | 0.38 | SpecRef S=64 | 4 / 6 | 0.75 | -2.0 (-8.0 to +4.0) |
| Transformer gate at break-even | 63 | 63.0% | 15 | 4 | 0.62 | 0.55 | SpecRef S=64 | 2 / 4 | 0.69 | -2.0 (-7.0 to +2.0) |
| Trees gate at 0.5 | 63 | 63.0% | 13 | 2 | 0.38 | 0.33 | SpecRef S=64 | 4 / 6 | 0.75 | -2.0 (-8.0 to +4.0) |
| GRU gate at 0.5 | 62 | 62.0% | 13 | 3 | 0.40 | 0.35 | SpecRef S=64 | 3 / 6 | 0.51 | -3.0 (-9.0 to +2.0) |
| Logistic regression gate at 0.5 | 61 | 61.0% | 12 | 3 | 0.36 | 0.31 | SpecRef S=64 | 3 / 7 | 0.34 | -4.0 (-10.0 to +2.0) |

**Line plus tail against exact-count entropy on the same drafts and per-draft counts**

| Setup | Correct (of 100) | Accuracy | Fixes (of 48) | Breaks (of 52) | Share edited | Masked share | Compared with | Wins / losses | p | Difference, points (95% interval) |
|---|---|---|---|---|---|---|---|---|---|---|
| Line plus tail, current router | 60 | 60.0% | 12 | 4 | 0.44 | 0.28 | Exact-count entropy for the current router | 11 / 4 | 0.12 | +7.0 (0.0 to +14.0) |
| Exact-count entropy for the current router | 53 | 53.0% | 2 | 1 | 0.44 | 0.28 |  |  |  |  |
| Line plus tail, GRU line router | 60 | 60.0% | 11 | 3 | 0.45 | 0.27 | Exact-count entropy for the GRU line router | 10 / 2 | 0.039 | +8.0 (+1.0 to +15.0) |
| Exact-count entropy for the GRU line router | 52 | 52.0% | 2 | 2 | 0.45 | 0.27 |  |  |  |  |
| Line plus tail, transformer line router | 61 | 61.0% | 13 | 4 | 0.44 | 0.26 | Exact-count entropy for the transformer line router | 12 / 4 | 0.077 | +8.0 (0.0 to +16.0) |
| Exact-count entropy for the transformer line router | 53 | 53.0% | 2 | 1 | 0.44 | 0.26 |  |  |  |  |

Line plus tail beside full SpecRef S=64 (a reference, not a matched comparison):

| Setup | Correct (of 100) | Accuracy | Fixes (of 48) | Breaks (of 52) | Share edited | Masked share | Compared with | Wins / losses | p | Difference, points (95% interval) |
|---|---|---|---|---|---|---|---|---|---|---|
| Line plus tail, current router | 60 | 60.0% | 12 | 4 | 0.44 | 0.28 | SpecRef S=64 | 7 / 12 | 0.36 | -5.0 (-14.0 to +3.0) |
| Line plus tail, GRU line router | 60 | 60.0% | 11 | 3 | 0.45 | 0.27 | SpecRef S=64 | 8 / 13 | 0.38 | -5.0 (-14.0 to +4.0) |
| Line plus tail, transformer line router | 61 | 61.0% | 13 | 4 | 0.44 | 0.26 | SpecRef S=64 | 9 / 13 | 0.52 | -4.0 (-13.0 to +5.0) |

**Baselines and controls**

| Setup | Correct (of 100) | Accuracy | Fixes (of 48) | Breaks (of 52) | Share edited | Masked share | Compared with | Wins / losses | p | Difference, points (95% interval) |
|---|---|---|---|---|---|---|---|---|---|---|
| SpecRef S=64 | 65 | 65.0% | 19 | 6 | 1.00 | 0.87 |  |  |  |  |
| SpecRef S=8 | 56 | 56.0% | 14 | 10 | 1.00 | 0.87 | SpecRef S=64 | 4 / 13 | 0.049 | -9.0 (-17.0 to -1.0) |
| Phi-2 draft | 52 | 52.0% | 0 | 0 | 0.00 | 0.00 | SpecRef S=64 | 6 / 19 | 0.015 | -13.0 (-23.0 to -4.0) |
| Perfect gate (ceiling) | 71 | 71.0% | 19 | 0 | 0.48 | 0.41 | SpecRef S=64 | 6 / 0 | 0.031 | +6.0 (+2.0 to +11.0) |

Random gate editing the GRU gate's 62 drafts: mean 60.1 correct over 10,000 draws. Draws at or above the GRU gate's 63: 1,484 of 10,000.

**Gate accuracy against share of drafts edited** (descriptive, correct out of 100; 100% is full SpecRef)

| Share of drafts edited | Logistic regression | Trees | GRU | Transformer |
|---|---|---|---|---|
| 10% | 57 | 55 | 56 | 57 |
| 20% | 59 | 58 | 60 | 63 |
| 30% | 62 | 64 | 60 | 61 |
| 40% | 62 | 64 | 62 | 63 |
| 50% | 61 | 64 | 61 | 62 |
| 60% | 64 | 63 | 62 | 63 |
| 70% | 64 | 64 | 64 | 62 |
| 80% | 64 | 66 | 65 | 64 |
| 90% | 66 | 66 | 65 | 65 |
| 100% | 65 | 65 | 65 | 65 |
