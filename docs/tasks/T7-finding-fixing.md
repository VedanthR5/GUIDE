# T7. Finding the first error and repairing its consequences

**RQ9, core.** Design prepared on Nov 19. The first cohort is the initially wrong drafts in the shared T2 pilot. The approved oracle inference is complete. Endpoint outcomes passed CPU verification. The blinded reasoning sample has one completed human review. Vedanth confirmed that Shiva Soundappan checked the full T7 result set. The second-person check is recorded in [PR #25](https://github.com/VedanthR5/GUIDE/pull/25). T3 code evaluation and the T2 confirmation proceed independently. The controlled development experiment and saved-edit analysis are complete. Independent predictive validation remains outstanding.

## Cohort and source records

Use the immutable Phi-2 dev cache, shared pilot IDs, LLaDA revision and `gsm8k-v3` scorer from [the T2 baseline](../../results/decomp_specref_dev/verification.json). Join each T5 annotation by problem ID and SHA-256 of the exact UTF-8 draft text. Map its line IDs to zero-based indices and half-open character offsets in that same draft. Keep the original frozen text for alignment, including whitespace. A scorer boundary may restrict the text shown to a reader. It must preserve original offsets.

Start with human-verified annotations. After independent double labeling, resolve disagreements before using that example as an oracle. Report cohort counts for localized errors, scorer/extraction discrepancies, no reasoning error, ambiguous or truncated drafts, and missing reviews. Only localized errors with resolvable spans enter the oracle comparisons. Keep the rest in the cohort accounting. Include correct drafts separately to measure false alarms and breaks under ordinary policies. An absent error line is not an oracle instruction for a correct draft.

## Use the saved T2 edits first

1. Recreate the original masks per draft **and seed** from the frozen scores, tokenizer and run manifest. The saved masked text represents the first seed. Compare the replay to stored views, per-seed counts and edit outcomes. Map each verified first-error line to its LLaDA tokens with `guide.align.line_token_ids`. Manually check ten alignments, including any boundary-spanning tokens. The function assigns such tokens to the first overlapping line; document uncertain alignments.
2. For a hard mask, record the fraction of the first-error tokens selected and whether the entire line was selected. For Soft, record mean and minimum strength over the error tokens as well as the positive-strength share. An all-positive mask gives the same binary touch indicator for every labeled span.
3. On initially wrong, localized drafts, report **covered and fixed, covered and still wrong, missed and fixed, and missed and still wrong**. Publish counts and denominators for repair given coverage and repair without coverage. Report zero denominators as unavailable. Summarize repeated seeds within each problem before uncertainty estimates. Evaluate errors on independently labeled spans; a correct numerical endpoint alone cannot verify a valid reasoning chain.
4. On initially correct drafts, report paired breaks, mask extent and verified correct spans where available. The proposal's per-token break model is an approximation. A correct final answer alone supplies no token-level truth labels.

## Controlled interventions after labels

Freeze the eligible IDs, adjudicated labels, draft hashes and alignment before inference. Use greedy S = 64 and the same frozen refiner and scorer in the selective arena. These interventions have natural draft-specific counts.

| Intervention | Token set | Paired comparison and interpretation |
|---|---|---|
| First erroneous step | All LLaDA tokens assigned to the verified first wrong line | Against entropy at that exact count. An advantage measures the value of giving the editor the human location. |
| First step and downstream dependencies | Union of tokens on the first wrong line and on later lines judged to depend on it | Against the first-step edit on the same draft, and against entropy at this larger exact count. The entropy comparison helps distinguish useful context from simply editing more. |
| Count-matched entropy | Highest transferred Phi-2 entropy scores among all draft tokens, with the existing stable tie ordering | Construct a control for each distinct oracle count on that draft. The two oracle interventions can need different controls. |

Require nonempty localized spans, downstream line IDs strictly after the first error, and exact oracle/control token counts on every example. A verified absence of dependents gives identical oracle masks. Keep that draft in the full-cohort estimate and show the subset with verified dependents separately. Use the T5 locked/adjudicated field `dependencies_reviewed`. For the expanded comparison, include only localized errors with an explicit reviewed dependency set. A known empty set is valid. Report how many localized cases lacked dependency judgments and retain those cases in the first-step-only analysis. Record masks, overlaps, token counts, pass counts, elapsed time and per-draft outcomes. Identical masks can reuse an edit when draft, model, decoding and seed also match.

**Measures.** Score final answers with the frozen extractor. Separately have human reviewers, blinded to the intervention, record whether the original step was repaired, whether dependent reasoning is consistent, whether a new material error was introduced, and whether the trace is unassessable. Report both endpoint fixes and verified reasoning repairs with their denominators and disagreements. Use paired problem bootstrap intervals and exact McNemar on binary paired outcomes. On drafts with reviewed dependents, estimate the incremental effect of adding dependencies by subtracting the change between the smaller and larger entropy-control edits from the change between the two oracle edits. Bootstrap that four-outcome contrast by problem. This measures targeted context beyond the observed effect of increasing the entropy budget. A covered step that stays wrong measures a different failure from an edit that fixes the local step but leaves a wrong final answer. Use a held-out cohort or independently measured oracle repair rates for any predictive claim about the finding-versus-fixing model.

**Compute and opportunity cost.** Existing T2 masks and outputs support the first analysis on CPU. Before oracle inference, measure eligible drafts and distinct masks, estimate passes and cost from logged S = 64 dev runs, check the joint budget with T3, and record the calculation. New outputs go in dedicated `results/rq9_*/` directories. No oracle estimate can be computed from blank annotation packets.

**Optional edit/no-edit gate.** A finder can abstain by retaining the draft. With a cutoff fixed on separate calibration data, evaluate this offline using the saved policy edits on both initially right and wrong examples. Compare with always editing and with a random gate at the same edit rate. Report correct drafts preserved **and** fixes forfeited. Keep gate optimization separate from the evaluation labels.

For the first offline gate calculation, use the existing full SpecRef edits on the original shared 100. Edit exactly when the existing arithmetic checker flags at least one line in the raw draft, using only the draft and question. This untrained gate has no tuned parameters. Compare with keeping every draft, editing every draft, and the analytical expectation of a uniform random gate that edits the same number. Treat this as exploratory. This calculation requires saved final-answer outcomes and supplies no human error locations.

The [CPU gate analysis](../../results/rq9_checker_gate_dev/gate.json) records each decision and paired outcome. Reproduce it with `python scripts/t7_checker_gate.py --cache <frozen-cache-directory>`. The gate analysis uses final-answer outcomes only.

The [pilot token map](../../results/rq9_oracle_prep/pilot_alignment.json) joins the frozen T5 reviewer packet to the exact LLaDA tokenizer revision without reading labels. Each line retains half-open character and token ranges and an explicit list of tokens crossing the visible boundary. An empty token range requires a separate alignment decision. Replay with `python scripts/t7_alignment.py --packet <T5 pilot.jsonl> --drafts <frozen drafts.jsonl> --out results/rq9_oracle_prep/pilot_alignment.json`. The machine alignment and ten-example manual check are complete.

## Results of the reviewed development experiment

The first wrong line and its downstream dependent lines are a more effective editing target than entropy at the same token count. Editing only the first wrong line fixed no final answers.

| Mask | Correct final answers | Fix rate | Mean masked share |
| --- | ---: | ---: | ---: |
| First wrong line | 0/31 | 0.0% | 0.14 |
| Entropy at its count | 0/31 | 0.0% | 0.14 |
| First wrong line and dependent lines | 11/31 | 35.5% | 0.40 |
| Entropy at its expanded count | 1/31 | 3.2% | 0.40 |

The expanded human-location mask improves the fix rate by 32.3 percentage points over its count-matched entropy control (paired 95% bootstrap interval 16.1 to 48.4 points, exact McNemar p = 0.0020). Ten drafts were fixed only by the expanded human-location mask and one by both methods. None was fixed only by the expanded entropy mask. These comparisons hold the token count constant within each draft. The four-arm incremental dependency contrast is also 32.3 points (same interval).

The experiment uses 31 eligible initially wrong drafts from the original 48 initially wrong shared-pilot drafts. The 17 exclusions comprise 12 unlocalizable drafts and five for which reviewers found no reasoning error. The [closeout export](../../results/rq9_oracle_07303cd70596af8f/closeout.json) accounts for each and publishes saved-mask coverage and conditional endpoint repair. No break rate or population-wide accuracy improvement can be inferred from a wrong-draft-only experiment.

One reviewer assessed eight plan-sampled drafts blind to intervention, covering all 32 edited solutions. Full reasoning repair requires correcting the first error, consistent downstream reasoning, and no new material error.

| Mask | First error repaired | Correct final answer | Full reasoning repair |
| --- | ---: | ---: | ---: |
| First wrong line | 0/8 | 0/8 | 0/8 |
| Entropy at its count | 0/8 | 0/8 | 0/8 |
| First wrong line and dependent lines | 3/8 | 3/8 | 2/8 |
| Entropy at its expanded count | 0/8 | 1/8 | 0/8 |

Two of the four correct final answers in this sample did not meet the full reasoning-repair criterion. The expanded mask introduced a new material error in three of the eight reviewed edits, so the final-answer result does not imply reliably correct reasoning. The reasoning sample is small and has one reviewer; the separate second-person check concerns the experimental results, not a second blind reasoning annotation.

The run evaluated 124 distinct masks, used 4,914 forward passes, and took 276.2 seconds (0.08 L40S GPU-hours, $0.15 estimated). CPU verification replayed all 124 saved answer scores. The team recorded the ten-case alignment review, the budget approval, the blinded reasoning review and the second-person results check.

Evidence: [four-arm metrics](../../results/rq9_oracle_07303cd70596af8f/metrics.json), [manifest](../../results/rq9_oracle_07303cd70596af8f/manifest.json), [runtime](../../results/rq9_oracle_07303cd70596af8f/runtime.json), [verification](../../results/rq9_oracle_07303cd70596af8f/verification.json), and [reasoning review summary](../../results/rq9_oracle_07303cd70596af8f/reasoning_review_summary.json). The run is registered as a non-final development experiment. The [generated figures and tables](../reviews/closeout/README.md) and per-draft outcome and mask-count export are available for review. Report inclusion requires team approval. Preserve the existing private source records and hashes.

### Execution handoff

Use the [ten-case alignment packet](../reviews/t7-token-alignment.md) and the [execution runbook](../reviews/t7-runbook.md). The saved T2 edits can be replayed on CPU now. The approved run used those adjudications and the signed alignment review. See the [paired endpoint metrics](../../results/rq9_oracle_07303cd70596af8f/metrics.json) and the [CPU verification receipt](../../results/rq9_oracle_07303cd70596af8f/verification.json). See the [blinded reasoning review summary](../../results/rq9_oracle_07303cd70596af8f/reasoning_review_summary.json). The original review and four candidate examples are stored in private intake.
