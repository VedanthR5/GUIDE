# T7. Finding the first error and repairing its consequences

**RQ9, core.** Design prepared on Nov 19. The first cohort is the initially wrong drafts in the shared T2 pilot. Oracle inference awaits verified T5 human labels and an alignment check. T3 code evaluation and the T2 confirmation proceed independently.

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

The [CPU gate analysis](../../results/rq9_checker_gate_dev/gate.json) records each decision and paired outcome. Reproduce it with `python scripts/t7_checker_gate.py --cache <frozen-cache-directory>`. Human error-location annotations are still pending.

The [pilot token map](../../results/rq9_oracle_prep/pilot_alignment.json) joins the frozen T5 reviewer packet to the exact LLaDA tokenizer revision without reading labels. Each line retains half-open character and token ranges and an explicit list of tokens crossing the visible boundary. An empty token range requires a separate alignment decision. Replay with `python scripts/t7_alignment.py --packet <T5 pilot.jsonl> --drafts <frozen drafts.jsonl> --out results/rq9_oracle_prep/pilot_alignment.json`. This is machine alignment. The ten-example manual check remains open.

### Oracle preflight handoff

After the T5 decisions have been adjudicated, run
`python scripts/t7_oracle_preflight.py --packet <pilot.jsonl> --drafts <frozen drafts.jsonl> --labels <adjudicated.jsonl> --alignment-review <review.json> --out <new plan.json>`.
The alignment review records the actual reviewer, date, SHA-256 of the frozen token map and unique approved pilot IDs in `reviewer`, `reviewed_at`, `alignment_sha256` and `approved_problem_ids`. Keep the review and its trace with the returned human work. The command replays alignment, selects initially wrong drafts with a localized error, and writes first-error masks and their exact-count controls. It adds the larger contrast where the reader verified a dependency judgment, including a checked absence of downstream dependents. Use the plan for a GPU cost estimate. No inference entry point is called by this command.
