# T5-finding  Finding mistakes: checker, router, LLM judge (RQ6)
RQ: RQ6              Status: todo
Depends on: T1 (test drafts), train drafts (configs to add: draft_gsm8k_train.yaml)
Steps:
  1. Checker coverage: share of wrong drafts with ≥1 flagged line; share of correct drafts where the checker fires (false alarms). Midway number.
  2. Hand labels: ~100 natural wrong drafts the checker misses; mark the first wrong line; a shared subset labeled by two people for agreement.
  3. LLM judge (different model family from Phi-2/LLaDA): label the first wrong line on the same drafts; human-review a random sample; report agreement.
  4. Router: line features from cache (line_hidden.npz + entropy stats), labels per docs/protocol.md, L2 logistic regression; variants without hidden states and with the checker flag.
  5. Evaluate AUROC / precision / recall on natural verified errors, the hand-labeled set, and ProcessBench (GSM8K part).
Outputs: data/labels/*.jsonl, results/rq6_*/
Feeds: Table (finding mistakes)
