# T3-D matched-count code masking

Each pair hides the same number of tokens on every draft, including zero-mask drafts.
Budget is the mean share of draft tokens hidden. Differences are statement minus entropy.

| Suite | Reference target | Budget | Statement fixes | Entropy fixes | Statement breaks | Entropy breaks |
|---|---|---:|---:|---:|---:|---:|
| MBPP | Full SpecRef | 0.37 | 8/326 | 5/326 | 28/174 | 9/174 |
| MBPP | Selective TopK | 0.12 | 2/326 | 1/326 | 5/174 | 2/174 |
| MBPP+ | Full SpecRef | 0.38 | 6/138 | 4/138 | 12/83 | 6/83 |
| MBPP+ | Selective TopK | 0.10 | 1/138 | 1/138 | 0/83 | 2/83 |

The paired summary includes confidence intervals, exact tests and diagnostics by parse route.
Results are non-final pending human verification.
