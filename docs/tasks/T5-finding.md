# T5-finding  Finding mistakes: checker, human labels, LLM judge, router (RQ6)
RQ: RQ6              Status: todo    Core (`decisions.md`, 2026-11-19)
Depends on: T1 dev drafts (frozen cache `t1_frozen_v2_cap384`). Train drafts are needed for the router only (config to add: `draft_gsm8k_train.yaml`).
Why it matters now: on the shared dev 100, entropy at the fixed rules' count fixed 3 of 48 wrong drafts, and the fixed rules fixed 15 (PR #15). Finding the mistake looks like the bottleneck. This card measures how well each finder locates real errors, and whether masking by it improves F and B.

TA requirements (`docs/proposal/feedback.md`), all mandatory:
- An equation can be arithmetically right but the wrong reasoning step. The checker catches arithmetic slips only, so report those and reasoning errors separately.
- Evaluate on human-labeled natural errors, not on synthetic or checker labels.
- A person reviews the LLM judge's labels. The judge's labels are predictions, not ground truth.

Steps:
  1. **Checker coverage** (CPU, can land before the midway). Run `src/guide/checker.py` on the 500 frozen dev drafts. Report:
     - the share of wrong drafts with at least one flagged line
     - false alarms: the share of correct drafts where it fires
     - the flags read by hand on 20 drafts
  2. **Hand labels.** About 100 natural wrong dev drafts, including drafts the checker misses. Mark the first wrong line, and give the error type: arithmetic, wrong operation, misread question, or other. A person labels a shared subset of at least 25 a second time. Report agreement. Labels follow `docs/protocol.md` "Labels for finding mistakes".
  3. **LLM judge** from a different model family than Phi-2 and LLaDA. It marks the first wrong line and explains why, without seeing the gold answer. Compare it with the hand labels, report false alarms on correct drafts, and have a person review a random sample of at least 20.
  4. **Router.** L2 logistic regression on line features: Phi-2 line hidden states, entropy statistics, token log-probabilities, and structure. Train on train drafts, labeled per the protocol. Variants: without hidden states, with the checker flag, and entropy only as the baseline.
  5. **Evaluate every finder** (entropy, checker, judge, router, and combinations) on the hand-labeled set and on ProcessBench (GSM8K part). The headline is the catch rate on real errors at a low false-alarm rate on correct drafts, not accuracy alone.
  6. **Masking by finder** (the core part of RQ10). Mask the lines each finder flags, matched in budget to an entropy run in the same arena. Report ΔF and ΔB against entropy and against SpecRef on the shared dev subset.

Acceptance checks:
  - hand-label agreement reported
  - judge reviewed by a person
  - no evaluation on synthetic mistakes
  - finder comparisons on the same drafts
  - masking runs at matched budget within one arena

Outputs: `data/labels/*.jsonl`, `results/rq6_*/`
Feeds: Table: finding mistakes (catch rate and false alarms). T7 (finding vs fixing) needs step 2's labels.
