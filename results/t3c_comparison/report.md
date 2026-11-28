# T3-C code masking results

Stochastic policy scores average across seeds for each problem. Fix and break counts are seed means.
Soft uses mean blend strength for its budget and reports touched share separately.

## humaneval

| Policy | Accuracy | Fixes | Breaks | Budget | Touched share |
|---|---:|---:|---:|---:|---:|
| specref | 41.5% | 3/89 | 10/75 | 0.79 | 0.79 |
| specref_tail_off | 42.1% | 4/89 | 10/75 | 0.77 | 0.77 |
| topk | 47.6% | 3/89 | 0/75 | 0.30 | 0.30 |
| thresh | 47.6% | 3/89 | 0/75 | 0.29 | 0.29 |
| graded | 47.4% | 2.67/89 | 0/75 | 0.30 | 0.30 |
| soft | 32.9% | 2/89 | 23/75 | 0.29 | 1.00 |
| random | 45.1% | 0.333/89 | 1.33/75 | 0.30 | 0.30 |

## humaneval+

| Policy | Accuracy | Fixes | Breaks | Budget | Touched share |
|---|---:|---:|---:|---:|---:|
| specref | 36.6% | 3/99 | 8/65 | 0.79 | 0.79 |
| specref_tail_off | 37.2% | 4/99 | 8/65 | 0.77 | 0.77 |
| topk | 40.9% | 2/99 | 0/65 | 0.30 | 0.30 |
| thresh | 40.9% | 2/99 | 0/65 | 0.29 | 0.29 |
| graded | 40.9% | 2/99 | 0/65 | 0.30 | 0.30 |
| soft | 28.0% | 1/99 | 20/65 | 0.29 | 1.00 |
| random | 38.8% | 0/99 | 1.33/65 | 0.30 | 0.30 |

## mbpp

| Policy | Accuracy | Fixes | Breaks | Budget | Touched share |
|---|---:|---:|---:|---:|---:|
| specref | 28.4% | 6/326 | 38/174 | 0.80 | 0.80 |
| specref_tail_off | 28.4% | 5/326 | 37/174 | 0.80 | 0.80 |
| topk | 34.4% | 4/326 | 6/174 | 0.30 | 0.30 |
| thresh | 34.8% | 5/326 | 5/174 | 0.31 | 0.31 |
| graded | 34.7% | 3.67/326 | 4.33/174 | 0.30 | 0.30 |
| soft | 25.2% | 3/326 | 51/174 | 0.31 | 1.00 |
| random | 34.7% | 2/326 | 2.67/174 | 0.30 | 0.30 |

## mbpp+

| Policy | Accuracy | Fixes | Breaks | Budget | Touched share |
|---|---:|---:|---:|---:|---:|
| specref | 33.0% | 6/138 | 16/83 | 0.82 | 0.82 |
| specref_tail_off | 33.5% | 6/138 | 15/83 | 0.81 | 0.81 |
| topk | 37.1% | 3/138 | 4/83 | 0.30 | 0.30 |
| thresh | 38.5% | 5/138 | 3/83 | 0.30 | 0.30 |
| graded | 37.6% | 3/138 | 3/83 | 0.30 | 0.30 |
| soft | 30.3% | 3/138 | 19/83 | 0.30 | 1.00 |
| random | 37.7% | 1.33/138 | 1/83 | 0.30 | 0.30 |
