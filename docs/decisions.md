# Decision log

Newest first. Each entry: date, decision, why. Protocol changes must be recorded here.

## 2026-12-02 (T5 draft-gates and line-router results approved for the final report)

Vedanth confirmed team approval of [PR #40](https://github.com/VedanthR5/GUIDE/pull/40), including its numerical findings, for the final manuscript. The approved evidence includes the primary GRU gate, the secondary exact-count line-router comparisons, the exploratory answer vote and the development-only Soft hints. Preserve those distinctions in the report. The original GSM8K judge-guided and code results retain their November 29 approvals.

For protocol rule 8, the independent replay uses stored outcomes: `python -m t5_gates.cli replay --set dev` and `python -m t5_gates.cli replay --set test`. Keep the original run artifacts and flags intact in this integration. The manuscript update will mark the evidence it uses as final through the reporting workflow. The separate [compute ledger](compute_log_t5_gates_modal.csv) covers the follow-up runs. Approval covers the completed work.

## 2026-11-30 (Proposed: T5 draft gates, line routers, S=8 vote and Soft hints on the 500 router drafts)

Proposed for team approval in the PR that adds the [card](tasks/T5-draft-gates.md). The card owner approved the runs on 2026-11-30, after the card and this entry were committed and before team review. The December 2 entry records the later team approval.

**What.** This extends RQ6 from finding the first wrong line to deciding, for each draft, whether to edit it at all.
- **Draft gates.** Four gates (logistic regression, gradient-boosted trees, GRU, transformer) are trained on the 500 train drafts of the 500-draft judge router. Each predicts whether a draft is wrong, and full SpecRef S=64 edits the draft only when the prediction is above a cutoff.
- **Line routers.** Three routers (the current router, a GRU and a transformer) choose the line where line plus tail starts.
- **Same evaluation.** The S=8 answer vote (an RQ5 filter) and Soft hints at SpecRef's positions (RQ7) are evaluated alongside.
- **Why.** SpecRef breaks correct drafts because it edits every draft. The saved-edit judge gate prevented more breaks than the fixes it gave up. This asks whether a cheap model on Phi-2's own signals can make the same decision without a judge call.

**Protocol.**
- **Rule 1.** Every fitted setting and cutoff comes from the 500 train drafts only: penalties and training settings by 5-fold cross-validation, break-even from SpecRef S=64's fix and break rates on those drafts, and 25% line cutoffs from out-of-fold scores of correct train drafts. Dev 400 is the evaluation set, and dev 100 is a descriptive side table. This entry records that train-only tuning satisfies rule 1: nothing is tuned on test, and nothing evaluated is tuned on.
- **Rule 2.** Gates, the vote and Soft hints build on SpecRef's own mask and edits. They are compared with full SpecRef as complete policies at their own budgets, as in T3-C, with a random gate editing the same number of drafts as the matched control. Each line plus tail arm is compared with exact-count entropy on the same drafts, as in the T5 development and test comparisons.
- **Rule 3.** The drafts are the frozen T1 dev and test drafts and the RQ6 train cohort. Nothing is redrafted for a comparison. Each draft's Phi-2 token IDs were regenerated under the frozen drafting settings, and the feature run stops unless they decode to the frozen text. Features then come from the generated tokens rather than re-tokenized text.
- **LLaDA.** Every LLaDA load names revision `08b83a6`, including SpecRef runs, which call `guide.pipeline.run_refine` unchanged with a pinned loader.
- **Test.** Test setups are chosen after dev 400 is scored, from train and dev results only, and recorded in a test plan committed before any test job. Gate and vote test arms reuse the saved SpecRef S=64 and S=8 test edits.
- **Rule 8.** An automated replay reproduces every reported number, and the PR names it. All runs start with `final: false`.

**Compute and code.**
- **Workspace and ledger.** Runs use a separate Modal workspace with the separate ledger `compute_log_t5_gates_modal.csv` and its own budget check, as for T3-C and T3-D. The manuscript update will list it as its own block in the final compute table. Every GPU launch needs a plan, a cost file and an approval file, copying the `t5_refine` flow.
- **Placement.** The code lives in a new top-level folder, `t5_gates/`, with its own Modal app. The ruff line in the `Makefile` and CI adds that folder, and pytest's path includes the repository root.
- **Shared files.** The shared core files `mask.py`, `pipeline.py`, `refine.py` and `modal_app.py` are not edited, because frozen math and code runs record their hashes. The existing `t5_refine` launcher is not reused: its frozen-source check no longer passes on main, and it covers only dev 100 and judge test runs.

[Card](tasks/T5-draft-gates.md)

## 2026-11-29 (Math results approved for the final report)

Vedanth relayed the team's approval to use the completed and independently verified math results in the final report. Marked `final: true`: the human-identified error experiment (`rq9_oracle_07303cd70596af8f`), the held-out GSM8K test confirmation (`rq6_refine_test_judge_d9a835d5d7ab_delta`), development judge-guided refinement (`rq6_refine_judge_cb969a7c1efe`), the finder comparison (`rq6_finders_dev/summary.json`), both router summaries and the three ProcessBench summaries. No verification receipt hashes these files, so the receipts stand. `scripts/t5_reproduce.py` now ignores the `final` flag when it compares a rerun with the committed file. Superseded runs and diagnostic fits stay non-final. Approval for the manuscript does not mean the deferred checker audit or any other deferred review was done. The exploratory and held-out distinctions, negative results, cohort exclusions and limitations stay as recorded. [Final report](../reports/final/main.tex)

## 2026-11-29 (Automated replay satisfies protocol rule 8, and the code results are final)

Vedanth relayed the team's decision that human verification is not required. An independent automated replay that reproduces a number from the saved outcomes now satisfies protocol rule 8, and the PR names the replay command. A second-person check remains an accepted alternative. The rule text in `protocol.md` is updated to match.

The team approved the T3-C and T3-D results for the final report. Both paired summaries are marked `final: true`. `scripts/t3c_verify.py` and `scripts/t3d_verify.py` regenerated both receipts and record that human review is not required. The report scripts keep the recorded approval when they replay a summary. [Protocol](protocol.md#hard-rules) · [Verification record](reviews/code-verification.md)

## 2026-11-29 (Closed the code research direction)

Vedanth directed that the T3-C and T3-D results are sufficient to answer RQ4 and close the code direction. Team approval is the merge of PR #37. Launch no further code experiments, including the optional HumanEval extension of T3-D. A new code experiment would need a new entry.

Report the evidence as it stands. T3-C compares complete policies, each at its own budget. T3-D compares placement at exactly the same count on every draft. Keep the two in separate tables. Report requested and realized budgets separately, and report Soft's mean blend strength beside its touched share. Keep the negative syntax-aware result. Statement masks broke more working MBPP programs than equal-count entropy at the higher count, and most of those programs still compiled. The final compute table counts the main ledger and both separate Modal ledgers in separate blocks. Each ledger keeps its own budget check, and the separate workspace keeps its own billing limit. Human verification under protocol rule 8 and manuscript approval remain open. A proposal to meet the numerical part of rule 8 with independent automated replay awaits a team decision and changes nothing until adopted. [T3 card](tasks/T3-code.md#t3-d-results-and-interpretation) · [Verification proposal](reviews/code-verification.md)

## 2026-11-28 (Approved T3-D held-out MBPP comparison)

Shiva relayed team approval for the frozen MBPP-first plan and asked to start. The approval binds the existing manifest and its 30-minute L40S reservation. Save both exact-count pairs on all 500 archived extraction-v3 drafts. Keep the validated statement rule, fallback, entropy scoring, refiner and seed. Reuse a saved SpecRef or TopK edit where its complete mask matches. Compare paired breaks on initially passing MBPP drafts as the primary endpoint. Use MBPP+ as a secondary check. HumanEval remains outside this run. [Approval receipt](../results/t3d_mbpp_test_freeze/approval.json) · [Frozen comparison](../results/t3d_mbpp_test_freeze/manifest.json)

## 2026-11-28 (T3-D syntax-aware validation preflight)

Start the previously proposed post-hoc code follow-up from the archived extraction-v3 MBPP validation drafts. Choose complete editable AST statements by token coverage, with summed mean entropy and source order resolving ties. Preserve headers and indentation. Use complete logical lines recognized by the tokenizer when extraction fails. Pair every syntax-aware mask with token-level entropy at its actual count, including zero masks. The validation plan shows that protected structure and indivisible statements make the natural SpecRef and selective TopK budgets impractical as realized targets. Treat those two saved policies as descriptive references. Run the prepared validation masks on one L40S in Shiva's Modal workspace using the existing pinned refiner and a separate validation ledger. Measure runtime and grade with the frozen base harness. The primary held-out endpoint is paired break-rate difference among passing drafts. GPU validation timing and team review precede held-out execution. [Task card](tasks/T3-code.md#t3-d--syntax-aware-masking-on-code) · [CPU plan](../results/t3d_validation/mask_plan.json)

## 2026-11-28 (Frozen T3-C code masking and separate Modal accounting)

Shiva relayed team approval for the T3-C comparison and its host. The five selective masking rules were calibrated on the 90 archived MBPP validation drafts under extraction v3 at a 0.30 target. The frozen manifest records the resolved policies, seeds, code, draft hashes, pinned 64-step greedy refiner and base and Plus grading settings. The saved SpecRef control had already been seen. No new held-out outcomes were used to select the policies or budgets. The position-150 tail-off diagnostic keeps the rest of the SpecRef mask and reports its natural masked share.

Run on one Modal L40S in Shiva's separate workspace, with a two-hour allowance and a separate compute ledger. The saved extraction-v3 SpecRef controls remain the baseline. Keep the new arms non-final pending verification and team review. [Manifest](../results/t3_code_freeze/t3c_manifest.json) · [Freeze and approval record](reviews/t3c-freeze.md) · [Separate compute ledger](compute_log_t3c_modal.csv)

## 2026-11-28 (Completed and verified the frozen T5 GSM8K test)

The standard Delta queue was several days out. Two one-hour interactive A100 allocations completed the original sealed mask plan through checkpoint resume. The fallback batch job was cancelled before it accrued GPU time. The first interactive job reached its time limit after saving 768 drafts. The second reused those drafts and completed the remaining 551. The original Delta result, local copy and all 21 checkpoints match. Slurm recorded 1.75 A100 GPU-hours across both jobs, or 3.50 allocation service units at the interactive charge factor. The decoder, scorer, model and mask hashes follow the original freeze. [Execution receipt](../results/rq6_refine_test_judge_d9a835d5d7ab_delta/execution.json) · [Frozen protocol](tasks/T5-test-confirmation.md)

At matched token counts on the same drafts, the judge suffix improved final-answer accuracy over entropy and increased breaks slightly. The judge gate reduced breaks at the cost of some fixes when reusing SpecRef. Those two contrasts isolate placement and selection respectively. Comparisons between newly generated edits and saved SpecRef involve different GPU types. The held-out endpoint measures final-answer correctness. Keep the results non-final pending team review for manuscript inclusion. [Results](../results/rq6_refine_test_judge_d9a835d5d7ab_delta/report.md) · [Independent verification](../results/rq6_refine_test_judge_d9a835d5d7ab_delta/verification.json)

## 2026-11-27 (Execution move from Modal to Delta for the frozen T5 test)

Modal terminated the original worker at the workspace billing limit before it saved any edits. Move the same sealed mask plan to one A100 on NCSA Delta. All three new policies use the same Delta runtime. The pin, scorer, decoding settings, draft cohort and masks remain frozen. Reuse the saved full SpecRef edits for the historical cross-policy reference and gate. Those edits ran on an L40S, so comparisons with that reference span GPU types. Record the completed Delta job's allocation hours separately from billed API and failed Modal costs. [Frozen test protocol](tasks/T5-test-confirmation.md) · [Execution runbook](reviews/t5-test-runbook.md)

## 2026-11-27 (Team decision: T5 exception to protocol rule 8, and remaining T5 manual reviews)

**Status.** The team agreed to minimize outstanding manual verification for T5 (relayed by Vedanth on [PR 33](https://github.com/VedanthR5/GUIDE/pull/33)). This entry applies to T5 only. It changes no other card and no completed human review.

1. **Rule 8 exception.** For T5, the separate second-person numerical review is replaced by independent automated reproduction of the committed numbers. No human numerical review was performed, and none is claimed. Two independent reproductions exist:
   - Vedanth reported that ChatGPT independently recalculated, at commit `3045a9f`, the accuracy, fixes and breaks of all nine new refinement arms, nine paired McNemar tests and the cohort consistency, and that all matched. That recalculation is recorded as reported. Its working files are not in the repository.
   - `scripts/t5_reproduce.py` recomputes every refinement arm and paired test from the committed per-draft outcomes and plans with its own McNemar code, checks the cohort against the frozen T2 baseline, and reruns every CPU analysis into a temporary directory for comparison with the committed file ([verification.json](../results/rq6_verification.json)).
2. **Deferred, not performed.** The step 1 checker audit (20 dev drafts) and the optional remaining annotation (53 expansion drafts and the 15-draft miss supplement) are deferred. Their packets stay unchanged. The step 1 acceptance check is open, not met. Every completed human review stays as recorded: the five locked returns and the adjudication, the second reader's overlap, the train arithmetic verdicts and T7's reviews.
3. **Judge train-label audit: not required, replaced by existing evidence.** The audit's stop rule withdraws the judge-supervised routers if more than 5 of 20 audited first lines are wrong, so it tests whether the judge's localized first lines are at least 75% right. That precision is already measured on more data with human or expert labels: 33 of 40 judge-localized pilot drafts (83%, Codex transport), 32 of 42 (76%, the API transport that produced the train labels) and 172 of 206 ProcessBench solutions (83%). The pilot drafts come from the same Phi-2 model and settings as the train drafts. A 20-draft audit would estimate the same quantity with a wider interval, so it is not scientifically necessary. It was not performed. Its packet stays in `data/labels/rq6_train/` unchanged. The judge-supervised routers are reportable with this stated limit: label precision near 76% may contribute to their null result against arithmetic labels, but it cannot create a false positive gain.

## 2026-11-27 (Adopted: the three T5 proposals below, on the owner's direction)

**Status.** Vedanth directed the adoption of the three proposals below, in the session that continued PR 33 after PR 25 merged ("The intended direction is to adopt the three proposals in PR #33 ... Record the approved decisions explicitly", and "Proceed immediately with implementation and all unblocked experiments"). They are in effect for T5 from that instruction. The team's final approval is the review and merge of [PR 33](https://github.com/VedanthR5/GUIDE/pull/33). If the team rejects any of them there, the runs that depend on it are withdrawn.

What each one changes, and what it does not:
1. **No separate 20-case dev judge audit.** The requirement "a person reviews the judge's labels" is met by the existing blind comparison, with the limits stated in that entry. The separate audit was **not performed** and is recorded as **waived and replaced**, not as done. Its packet stays unchanged.
2. **Judge labels for router training on train drafts.** Adopted with one change to step 5. The 20-draft audit of judge train labels no longer has to finish before fitting. It gates whether the judge-supervised routers are reported. If the auditor rejects more than 5 of the 20 audited first lines, those routers are withdrawn and not reported. The auditor sees only the train drafts and the judge's labels, never any dev result, so fitting first cannot bias the audit. This audit is a new human review on train drafts, not a repeat of any dev review. It is the only review that blocks reporting the judge-supervised router.
3. **Finder-guided refinement that also hides what follows the error.** Adopted as written, with one more control the owner asked for: a finder-free suffix that hides the last part of every draft, at the same mean masked share as the judge's line plus tail. A suffix at the exact per-draft count is still not run, because it hides the same tokens as line plus tail. GPU launches need a committed plan, a cost reserve inside the monthly budget and an approval record that binds that plan.

## 2026-11-27 (Adopted, see above: no separate 20-case judge audit on dev)

**Status.** Requested by the owner on [PR 33](https://github.com/VedanthR5/GUIDE/pull/33) and adopted on the owner's direction (entry above). The T5 card lists the 20-case audit as waived and replaced, not as performed. The packet and all review records stay unchanged.

**Request.** Do not schedule the separate 20-case judge audit as another review cycle. Use the human reference already collected, and the independent overlap, for the judge comparison.

**Does the existing review meet the requirement?** The TA asked that a person review the judge's labels, because they are predictions and not ground truth. The protocol asks for a person to review a random sample and for agreement with the hand labels to be reported. The existing record meets the second part fully and most of the first:
- Every one of the 64 judge predictions has a blind human label made before the judge was opened, and 15 of those drafts were also read by a second person. That is more drafts than the 20-case sample.
- Agreement is reported: status on 58 of 64 drafts, first wrong line on 33 of 34 localized errors, error type on 26 of 34.
- What it does not do is have a person read the judge's own explanation. The 20-case audit was designed to catch cases where the judge is right and the reference is not. Two of the seven disagreements look like that on a quick read (gsm8k-dev-4240 and gsm8k-dev-54), but no person has ruled on them.

If the team approves, report the judge comparison as "checked against blind human labels on every judged draft" and not as "audited by a person". This does not cover judge labels on train drafts, which have no human reference (see the judge-label proposal below).

## 2026-11-27 (Adopted, see above: finder-guided refinement also hides what follows the error)

**Status.** Adopted on the owner's direction (entry above). It changes T5 step 6, which masked only the lines a finder flags.

**Why.** In T7's oracle run ([PR 25](https://github.com/VedanthR5/GUIDE/pull/25) at `e470ea4`), hiding only the human-verified first wrong line repaired 0 of 31 wrong drafts. Entropy at the same token count also repaired 0. Hiding that line plus the later lines a reader marked as depending on it repaired 11 of 31, against 1 of 31 for entropy at the same count on each draft. These are final-answer outcomes. Since this entry was written, PR 25 merged with its blinded reasoning review of 8 drafts and a second-person check of the results. The expanded mask fully repaired the reasoning in 2 of 8 reviewed drafts and introduced a new material error in 3, so a fixed final answer does not mean fixed reasoning. If the true first line alone never helps, a finder's first line alone is unlikely to help either.

**CPU preview.** The [mask preview](../results/rq6_finders_dev/mask_preview.json) covers the 62 nonempty pilot drafts. Hiding everything from the judge's flagged line to the end covers the first error and every reader-marked dependent in all 31 drafts with a localized error. It hides 50% of the tokens in wrong drafts on average and leaves 12 of 16 correct-answer drafts untouched. The judge's line plus an automatic numeric trace covers every marked dependent in only 12 of 31 drafts, because the trace misses dependence written in words. Full SpecRef hides 87% of every draft.

**Design.**
- Same shared dev 100, frozen Phi-2 drafts, LLaDA revision, greedy S = 64 and `gsm8k-v3` scorer. Selective-math arena (`specref_expand: false`). Cutoffs come from the committed [label-free calibration](../results/rq6_finders_dev/calibration.json).
- Finders: the judge first, then the router chosen before evaluation. Entropy is the baseline. Checker-guided masking is not run: the checker finds 5 of 43 first errors, so its arms would mostly abstain and add cost without answering the question (owner direction to avoid a full sweep).
- **Finder-free suffix** (added on adoption): hide the last ⌈f·n⌉ tokens of every draft, where f is the mean judge line-plus-tail masked share over the 100 drafts (abstentions count as 0). f uses only the judge's flags and token counts, never an outcome. This separates "deciding whether and where to edit" from "editing the end of the draft".
- Policies for each finder. **Line plus tail** hides every token from the start of the first flagged line to the end of the draft. **Line plus trace** hides the flagged line and the lines the numeric trace links to it. A finder that flags nothing leaves the draft unchanged, and that abstention counts in F and B.
- Control on the same draft with the same number of hidden tokens: **entropy**, the highest-entropy tokens anywhere. A same-count blind suffix is not a separate control for line plus tail, because the two hide the identical tokens. The three questions are separated this way. **Where to edit**: judge line plus tail against entropy at the same count on the same drafts (same drafts edited, same token count, different tokens). **Whether to edit**: judge line plus tail against the finder-free suffix at the same mean share, plus an offline gate on the saved full-SpecRef edits that keeps every draft the judge calls clean (CPU only). **How much to rewrite**: judge line plus tail against judge line plus trace. The earlier idea of an entropy-top-line-plus-tail arm is dropped, because entropy's top line fires on every draft and so mixes "where" with "whether".
- References: the existing full SpecRef run and no edit.
- Oracle follow-up for T7 on its 31 drafts: the human line plus tail against the completed human line plus dependents. This asks whether a precise dependency set matters or whether hiding everything after the error works as well. Answered on CPU without new inference: on 30 of the 31 drafts the judge's first line is the human first line, so the judge tail run already contains the human tail mask. It fixed 18 of 31 against 11 for human line plus dependents ([oracle_tail_proxy.json](../results/rq6_refine_dev/oracle_tail_proxy.json)).
- Primary comparison: judge line plus tail against entropy at the same per-draft count. Report F, B, A, paired bootstrap intervals, exact McNemar tests, realized masked share, abstentions, forward passes, seconds per problem and GPU cost.
- The judge has no predictions for the 36 shared-100 drafts outside the pilot packets. Running it on them uses the frozen judge settings.

**Cost.** About 350 distinct masks at T7's logged rate of about 2.2 seconds each comes to roughly 13 L40S minutes, about $0.45. Plan for $1.

## 2026-11-27 (Adopted with a changed audit gate, see above: judge labels for router training on train drafts)

**Status.** Adopted on the owner's direction, with the audit gate in step 5 changed as described in the entry above. Both label sources are fitted and reported side by side.

**Problem.** Under the protocol, a line is positive only where the checker finds a wrong equation and a person confirms it. In the 200-draft train pilot, at most 39 lines in 36 drafts can become positives, all of them arithmetic. 62 of the 93 drafts with a wrong final answer have no positive at all ([label audit](../results/rq6_router_train/label_audit.json)). On the frozen human reference, 31 of the 43 localized first errors are not arithmetic (19 wrong operations, 11 misread questions and 1 other), and the checker finds none of them ([finder comparison](../results/rq6_finders_dev/summary.json)). A router trained this way sees no example of the errors that dominate. Every negative also comes from a correct-answer draft, so the router can learn which drafts are wrong instead of which line is wrong.

**Evidence the judge can teach.** On the 34 pilot drafts with a human-localized error, the blind judge named the same first wrong line in 33. It flagged 1 of 16 drafts that readers found clean. Scored against the second reader alone, it matched 6 of 7 first lines. The two human readings matched each other on 6 of the same 7.

**Proposed change.**
1. The change covers router training labels only. Evaluation stays on the frozen human reference and the GSM8K part of ProcessBench. Judge outputs on dev drafts never become training labels.
2. Only train-split drafts are used: the 200 pilot drafts (`ids_sha256` `b9bf88a2767c`) and any later train expansion. Dev, test and the human packets are excluded.
3. The judge is the same one that was evaluated: the frozen prompt and schema, GPT-6.1 Terra at medium reasoning, and tool-free sessions that see only the question and numbered lines. Run one prediction per draft and keep a hash receipt.
4. Labels follow the judge. Its first wrong line is positive. Lines before that line are negatives at full weight. Lines after it are unlabeled, since they may carry the error forward. In a correct-answer draft the judge calls clean, lines get the protocol's negative weights. Drafts where the judge and the final-answer score disagree, and drafts the judge calls unlocalizable, are left out. A human-verified arithmetic positive stays positive.
5. Before fitting, one person audits 20 judge-labeled train drafts drawn at random with seed 10423. If they reject more than a quarter of the audited first lines, stop and report instead of fitting.
6. Fit every feature variant twice, once with protocol labels and once with judge labels, on the same draft IDs, and report both. A judge-label router distills the judge into cheap Phi-2 features, so it should not be expected to beat the judge. It is useful if it recovers much of the judge's localization at a small fraction of the cost.

**Cost.** 200 judge sessions through the same Codex CLI as the dev pilot. No GPU.

**Consistency.** The 2026-11-17 entry already planned the LLM judge "to label reasoning errors the checker misses, always with human review of a sample".

## 2026-11-24 (Syntax-aware code masking follow-up)

Vedanth requested a focused T3-D follow-up within the T3 card after the midway question about code structure. Full SpecRef hides about 80% of MBPP code, breaks 38 working programs and fixes 6 failing ones. Test complete statement masks targeting the full SpecRef count and the existing 30% selective budget, with entropy controls at the actual count. Keep frozen extraction v3 drafts, model settings and test harness. Check the new policy on MBPP validation and freeze settings before new held-out comparisons. Keep unparseable drafts through a documented fallback. This is a post-hoc follow-up to the observed code controls. See [T3-D](tasks/T3-code.md#t3-d--syntax-aware-masking-on-code).

No protocol change or new research question. T3-C, T5 and T7 remain priorities. The card does not authorize GPU launches before validation preflight, a budget check and team review.

## 2026-11-19 (T3 extraction v3: end a code body at its first top-level line, found after held-out outcomes)

**Change.** The code stop rule now also ends an indented function body at its first line that starts in column 0, skipping lines inside multiline strings. Before, it stopped only at explicit markers such as `# Test the function`. The freeze moves to `protocol: t3-code-v2` with `extraction: python-continuation-extract-v3`. Prompt, cap, models, masks, harness and test settings are unchanged.

**Why.** Under extraction v2, 108 of the 164 HumanEval test drafts failed extraction. Phi-2 often wrote a correct function, then kept inventing new functions or forum-style answers until the 384-token cap cut one off mid-docstring, so the whole text failed to parse. That is a parser bug, not a model result, and it made the HumanEval draft pass rate 12.2% (20 of 164). Code benchmarks conventionally stop a completion at the next top-level definition or statement (`\ndef`, `\nclass`, `\nif`, `\nprint`, `\n#`). See [MultiPL-E](https://arxiv.org/pdf/2208.08227) and [Proxy-tuning](https://arxiv.org/pdf/2401.08565), which uses the Codex HumanEval settings. The new rule is the general form of those stops and was not fitted to any outcome.

**Disclosure.** This was found after reading held-out outcomes, so it breaks the protocol rule 9 ordering. Reasons it is still a fair correction: the rule is the standard one, and it was chosen from the failing draft texts and how many cut drafts parse, before any test was run under v3. On MBPP validation, where settings were chosen, it changes the text of only 2 of 90 drafts (the 2 v2 extraction failures). No validation pass or fail flips in either arm ([validation check](../results/t3_code_freeze/extraction_v3_validation.json), `scripts/t3_extraction_v3_validation.py`). The freeze missed the bug because MBPP prompts end in a signature, while HumanEval prompts end in a docstring full of examples that pushes Phi-2 to keep writing.

**Rerun.** The cached Phi-2 test drafts are cut on a token boundary by `guide.code_draft.cut_cached_draft`. Phi-2 is causal, so the kept tokens' features do not change and Phi-2 is not rerun. Only the LLaDA SpecRef refinement is rerun (`modal run modal_app.py::t3_heldout_cut_control --benchmark <humaneval|mbpp>`), into `results/t3b_*_specref_cut_test/`. These supersede `results/t3b_*_specref_test/`, which stay committed as the v2 record and replay at commit a0a26da. The MBPP validation mask receipt was calibrated on v2 validation drafts. It is used only by T3-C, whose budgets must be recalibrated under v3 before T3-C runs.

## 2026-11-19 (T3 MBPP Plus entry-point alignment)

The pinned full MBPP test cohort and MBPP Plus release share task IDs. Several shared IDs have differing callable names in the two published releases. The frozen adapter requires the same task ID and entry point. Apply that requirement symmetrically before scoring either MBPP Plus arm, list excluded name mismatches and the resulting denominator, and keep every task in the full MBPP base denominator. This clarification used only dataset metadata and precedes inspection of MBPP model outcomes. HumanEval and the frozen draft, extraction, mask and test settings retain their prior versions.

## 2026-11-19 (T3 code settings freeze before held-out evaluation)

Freeze the code settings in [t3_code_freeze.yaml](../configs/t3_code_freeze.yaml) and the resolved masks in the [MBPP validation calibration receipt](../results/t3_code_freeze/validation_masks.json). The receipt hashes the exact cohort and source shards from the completed [paired MBPP validation control](../results/t3b_mbpp_validation/paired_summary.json). No held-out code outcomes were loaded or used to choose settings. Reproduce the calibration with python scripts/t3_freeze_code.py before test scoring.

Use the release-pinned HumanEval and full MBPP test cohorts, the frozen Phi-2 and LLaDA revisions, greedy 4-bit Phi-2 with a 384-token continuation cap, the original HumanEval prefix or the validated MBPP description and signature, and the v2 completion extraction and stop rules. Run LLaDA greedily with 64 steps. Score base with the recorded Seatbelt limits under Python 3.12.15 and Plus with the pinned offline EvalPlus sandbox. Use the same drafts, test IDs and executable extraction across arms. Keep extraction failures in the denominator. Record any reference failures and failure categories under the frozen harness. Report test suite denominators separately and do not tune from held-out outcomes.

Run the original full SpecRef control first on each benchmark. Keep its tail-off contrast as a diagnostic. Freeze one 30% mean budget in the selective arena for TopK, Thresh, Graded, Soft and Random. The choice follows the middle selective budget in GSM8K and avoids applying the fixed math window as a budget floor on code, where operators are common. Use widths and seeds from the config. The five masks are calibrated on the same nonempty MBPP validation drafts, with Graded and Random matched in expectation. Report Soft's blend and touched shares separately. Report test realized shares as observed. The full SpecRef and tail-off controls retain their natural counts. Use paired task bootstrap intervals and exact tests for binary paired comparisons. Average stochastic seeds by task and use predesignated seed zero for their exact test.

The budgeted first execution is the paired full SpecRef control. Policy comparisons reuse the same cached held-out drafts. Preserve every result and record any changes as a new dated decision.

## 2026-11-19 (Confirmation and parallel research, approved by Vedanth)

The exploratory T2 masking phase is complete. Vedanth authorized one paired confirmation before the midway, in parallel with T3 and T5. It uses the exact 400-problem complement of the shared 100 in the frozen 500-problem GSM8K dev pool. The first 100 informed the hypothesis. Reserve the new paired refinement outcomes for the prespecified comparison.

**Hypothesis.** On initially wrong drafts, the fixed math window and position-150 tail together repair more final answers than choosing the same number of tokens by entropy on each draft. Report the paired difference in fix rate as primary, with final accuracy, breaks on initially correct drafts, paired wins and losses, token coverage, actual passes and runtime as secondary outcomes. The committed experiment-specific analysis plan precedes inference. Report both directions of change whatever the outcome. Reuse the frozen draft bytes, scorer, mask definitions, refiner revision and S = 64. Error-location coverage requires independent annotations. Other exploratory masking runs remain deferred.

**Other core work.** T3 starts code evaluation on MBPP validation and controlled fixtures. Record all settings required by protocol rule 9 before reading held-out test correctness. T5 starts checker coverage and human annotation on frozen drafts. The separate-family judge and trained router remain core, with human labels for evaluation and separate training data for the router. T7 compares editing a verified first error, editing that error and its downstream dependencies, and count-matched entropy controls. Measure repair on both covered and missed errors. Human verification of the input error locations precedes oracle inference.

**PR 18 review.** Vedanth explicitly waived its five-edit manual sample. The CSV contains blank judgments. The independent CPU checks and CI passed. Protocol rule 8 still requires a second-person rerun or spot-check before report use, or a team-approved exception. [Recorded waiver](https://github.com/VedanthR5/GUIDE/pull/18#issuecomment-7004243711).

## 2026-11-19 (T3-A validation settings)

For T3-A, the base harness uses one isolated macOS Seatbelt worker per problem. The trusted parent enforces a one-second per-test wall limit, a sixty-second whole-problem limit and a 512 MiB resident-memory bound. Generated code has no network access. The validation run uses Python 3.12.15, the pinned MBPP full validation split, and its standard base assertions. The HumanEval entry point is exercised with controlled fixtures. The [validation receipt](https://github.com/VedanthR5/GUIDE/blob/feature/t3-code-harness/results/t3_harness_validation/canonical_summary.json) records the canonical checks and source hashes.

The Phi-2 pilot used task comments and a function signature for MBPP, greedy 4-bit generation, and a 384-token cap. Frozen raw validation continuations support replay of stopping and extraction. Two column-zero comment markers, `# Test the function` and `# Write a function`, delimit examples or a new task in the pilot. Keep the cap and these candidate extraction boundaries for validation. Code masking budgets, the comparison configs and the complete code scoring workflow still require the rule 9 freeze before anyone reads held-out benchmark outcomes. The EvalPlus scorer uses its own released cases and denominators.

## 2026-11-19 (Direction reset after the midway runs, needs team approval)

**What happened.** By the night of Nov 18 the project had a verified GSM8K replication and a deep set of GSM8K masking ablations. Half of what the proposal promised had not started:
- code (HumanEval, MBPP)
- Thresh and Soft
- the checker on real drafts, the hand labels, the LLM judge, and the router
- finding vs fixing

Four things caused the drift:
1. **The scorer.** Fixing answer extraction (T0b, then `gsm8k-v2` and `v3`, then the blind checks) took about a day and a half. It was necessary.
2. **The midway target.** The midway target (2026-11-17 night) narrowed to the replication plus the masking pilot, and every later prompt chased that target without checking it against the full plan.
3. **Missing cards.** Cards for the later stages (T3, T4, T6, T7, T8) were never written, so no agent picked them up.
4. **RQ1 narrowed.** `docs/research_questions.md` narrowed RQ1 to GSM8K only, and "RQ1 met" was reported without saying so.

The TA's feedback asked us to pick three or four core questions and avoid adding methods. It did not ask us to drop code, the router, or the judge. **"Focus" never means dropping those.**

**Decision.** The project has four objectives:

| Objective | RQs | What it needs |
|---|---|---|
| 1. Refinement tension across domains | RQ1, RQ4 | GSM8K replication (done) and SpecRef on HumanEval(+) and MBPP(+) as a control |
| 2. Which masking rules reduce damage | RQ2, RQ3, RQ7 | TopK, Thresh, Graded, Soft, and Random at matched budgets, on GSM8K and then code |
| 3. Finding errors | RQ6 | Checker coverage, about 100 human labels of the first wrong step (double-labeled subset), an LLM judge from another model family with human review, and the learned router |
| 4. Finding vs fixing | RQ9 | Mask coverage of verified errors and repair once covered |

- **Core:** RQ1, RQ2, RQ3, RQ4, RQ6, RQ7, and RQ9.
- **Stretch, kept but not scheduled:**
  - RQ5 (the selection grid)
  - RQ8 (the latent editor)
  - the broad RQ10 grid
  - LLaDA alone
  - step counts other than S = 8 and 64

  The router-guided masking runs needed for objective 3 stay core even though RQ10 is stretch.
- **SpecRef on code is a control arm, not a replication target.** It runs on our own frozen code drafts and test harness, so every masking rule can be compared with it per problem (F and B are paired). The paper's 44.51% → 25.61% on HumanEval is context only. If SpecRef doesn't break code in our setup, that's a finding and changes objective 2 for code.
- **Code splits** (protocol amendment below): MBPP's 90 validation problems are for code calibration only. MBPP's 500 test problems and HumanEval's 164 are untouched until settings are frozen. Sizes are from the MBPP dataset card (`full` config: 374 train, 90 validation, 500 test, 10 prompt), checked 2026-11-19.
- **GSM8K ablations are paused.** Finishing approved runs (Thresh and Soft next), verification, bug fixes, and reporting continue. The held-out 400 dev confirmation of the PR #15 and #16 findings stays planned, with its hypotheses written down before it runs.
- **Soft is reported with its touched share.** Every position Soft touches is regenerated by LLaDA, however weak its blend (`src/guide/refine.py`). A Soft run at mean strength 0.30 can rewrite many more positions than TopK at 0.30. Soft results report mean strength, touched share, forward passes, and the share of draft tokens actually changed, and they aren't claimed as matched-budget wins without that context.
- **Finding vs fixing needs labels.** Saved masked views show what was hidden, not where the mistake is. RQ9 numbers wait on T5's verified error locations.

**Proposed milestones (team to confirm dates):**

| By | What |
|---|---|
| Fri Nov 20 | Midway. GSM8K replication, masking pilot, Thresh and Soft if they land, checker coverage if it lands |
| Wed Nov 25 | T3-A code harness tested. T3-B code drafts frozen. T5 checker coverage done and hand labels started |
| Nov 28 to Dec 1 (liaison 2) | SpecRef code control with paired A0, A, F, and B. Hand labels and judge evaluation done |
| Wed Dec 2 (poster PDF) | Five rules on code (T3-C). Router trained. First finding-vs-fixing numbers (T7) |
| Thu Dec 10 (final) | Held-out 400 dev confirmation. Frozen settings on test |

Course dates are from `docs/course/project-handout.md`. The poster PDF date is written there as "Wednesday, November 2nd," likely Dec 2.

## 2026-11-18 (LLaDA revision record, pending team review)

Every GUIDE refine run so far loaded `GSAI-ML/LLaDA-8B-Instruct` from the Hub's `main` branch with no
pinned revision. That revision is `08b83a6feb34df1a6011b80c3c00c7563e963b07`. The evidence:

- The Hub API (checked 2026-11-18) shows `main` at that commit, last changed 2025-10-21, before any GUIDE run.
- `results/decomp_specref_dev/runtime.json` recorded it inside that run's container.
- Each T2 dev run's container held only that snapshot. Each one is recorded in `results/<run>/runtime.json`.

`src/guide/refine.py` loads the model without a revision argument, and no config key sets one, so
`configs/base.yaml` does not pin it. Pinning it would need a code change, which this record does not make.
The run manifests have no notes field and are not edited. The `runtime.json` files next to them hold the
record. If `main` moves, later runs would load a different model, so check it before launching.

## 2026-11-18 (T1 scorer and replication sequence, team-approved)

Freeze `gsm8k-v3` for drafts and edits. Scoring trims the six frozen generation markers plus
`\nNow, let's move on to` and `<|begin_logical_puzzles|>`. Generation still uses the six
markers approved at T0b, the current Phi-2 prompt, the frozen revision, and the 384-token cap.
Preserve the T1 cache and historical v2 scores. The scorer suppresses numbered reasoning
headings and reads quantities in a concluding sentence without a fixed verb list.

The team approved at most three correctness-label flips in a random blind check of 50
fresh dev drafts and the same criterion for 50 shared-subset SpecRef edits. Compare readings
before joining gold. The draft check passed with one flip. Its exact binomial interval and
disagreement evidence are in the [blind review](../results/t1_dev_draft_v3/fresh_unseen_review/summary.json).
Test generation can run independently with scoring deferred. Test scoring and the paired
S = 64 and S = 8 refinements are subsequent work. The baseline keeps its existing final flag.
Generate baseline report tables only after the edit check passes.

## 2026-11-18 (T0b draft stopping and scoring, approved by the team)

Approved stop markers are `\nFollow-up`, `\nExercise`, `\nPh.D.-level Essay:`, `\nTopic:`, `\nComplete detailed textbook-level solutions`, and `\nQuestion:`. The T0b card records each marker's evidence from all 100 pilot drafts and a check against all 500 dev reference solutions. Preserve numbered `Question 1:` reasoning headings. Trim the delimiter before the teacher-forced feature pass. Stop settings are part of cache identity.

Approved primary scorer `gsm8k-v2` applies equally to drafts and every edit. Explicit numeric boxes, hash answers, answer phrases, and answer tokens must agree. Conflicts return `ambiguous`, counted separately from `none`, with both scored wrong. Ignore numbered `Answer: 1. First ...` introductions. Before the last-number fallback, take the first quantity in the final prose sentence, after removing a list ordinal and a leading purpose clause. Equations keep last-number fallback. Malformed boxes and unfinished equals signs still block fallback when no explicit claim exists. Boxed percentages are represented in percentage units, so `\boxed{60\%}` means 60. The final-sentence heuristic changes five current drafts and still misreads the separate counts in 4959. It is a lexical rule rather than semantic task validation.

Rescore both saved dev pilots on CPU into versioned sibling outputs, leaving original metrics and caches untouched. LLaDA's released OpenCompass last-number-before-`Question:` rule is one sensitivity column, not a second headline metric. The boxed prompt is dropped. Use the current prompt. A separate cache at 384 redrafts only the nine current-prompt max-token rows. It supplies cap evidence without choosing a cap or launching refinement.

Vedanth Ramanathan personally adjudicated all 67 original disputes, with ChatGPT helping draft the [human audit](reviews/pr9-human-audit.md). The review was not blind to parser and GPT-6.2 Sol readings and did not use gold answers. The current-prompt sheet now contains all 21 human confirmations, including the nine changed readings committed in `a051ad0`. Vedanth accepts the separate counts in 4959 as answering the question. The frozen lexical scorer still extracts 21, and its documented limitation is accepted. The 13 parser/blind-reader disagreements remain recorded. Human confirmations do not replace the primary scorer or make these pilots final.

**Approved by the team on 2026-11-18:** 384 new draft tokens, the current prompt, `gsm8k-v2` with its percentage and ambiguity conventions and the accepted limitation on 4959, and all six stop markers. [Approval and instructions](https://github.com/VedanthR5/GUIDE/pull/9#issuecomment-6971698800). `configs/base.yaml` records the 384-token default. The cap check measured additional completed conclusions and estimated 3.60% more token-pass work on the 50-problem pilot. That cost estimate is not a measured refinement runtime.

These settings are frozen for T1. Any subsequent change requires a new dated decisions entry. The approved next sequence is to draft all 500 dev problems, check the frozen scorer blind on 50 fresh dev drafts, and only then proceed to test drafting and refinement. That is a separate task and is not launched by this approval-record update. All T0b pilots remain non-final. See [T0b card](tasks/T0b-stop-and-score.md) for generated tables, evidence, and cap-check results.

## 2026-11-17 (T0 smoke)
- T0 uses a process interrupt and a fresh worker on the same smoke cache to verify resume. Its independent S = 64 timing probe uses one cached dev example and has its own compute-log row.
- A rate with an empty conditioning group is written as JSON null. The underlying metric definition is unchanged.
- The smoke answer review found follow-up text and unfinished answers that the current numeric fallback misreads. See `results/smoke_specref_s8/answer_review.csv`. Scoring remains open for review before T1.

## 2026-11-17 (late night, Modal GPU)
- **Agents verify objective claims** (prices, specs, commands, formats, paper details) with a search or the docs before stating them, cite the source, and label anything unverified. Added to `AGENTS.md` hard rules after unverified estimates caused confusion.
- **Modal's default GPU is now the L40S** (was the A10G), and `GUIDE_MODAL_GPU` overrides it per launch. Modal lists the L40S at about $1.95 per GPU-hour. GUIDE throughput and cost per problem will be measured in T0. The price table records the on-demand GPU rates from [Modal pricing](https://modal.com/pricing).

## 2026-11-17 (late night)
- **Platforms:** any GPU that fits LLaDA-8B, on Colab, Modal, or anywhere else. No platform is required for any card. README "Colab or Modal?" has guidance, not rules.
- **Resume:** drafts and refine results are written one problem at a time, and a rerun with the same settings continues where it stopped. A rerun with different settings under the same `run_name` stops with an error.
- **Compute table:** adds a column pricing every run at Modal's on-demand rate for the same GPU, so Colab hours get a dollar equivalent for the report.

## 2026-11-17 (night)
After an independent review of the roadmap (another model, given `claude/roadmap-review-brief.md`, the proposal, and the TA feedback), the team adopted this midway plan. It refines the evening entry below.
- **Selective math is the primary arena for RQ2.** It keeps the proposal's question: can a rule find the suspect numbers while leaving correct reasoning alone, at the same budget? The all-math-hidden arena is a full second study in the midway, not a gate or a single run.
- **Midway target, not a requirement.** Configs exist for all of the set below. Run as much as GPU time allows, in the priority order in `docs/tasks/T2-masking.md`, and don't hold a run back waiting for another run's result. The target is three budgets per arena on the shared dev subset. If time is short, a reasonable minimum for Friday is the replication, the mask shares, and TopK vs Graded at one budget per arena. Report unfinished rows as clearly labeled skeleton rows.

  | Block | Runs configured |
  |---|---|
  | Replication (test) | Phi-2 alone, full SpecRef at S = 8 and S = 64, same test problem IDs |
  | Selective math (dev) | TopK and Graded at ρ = 0.15, 0.30, 0.45. Thresh, Random, Soft at 0.30 |
  | All math hidden (dev) | TopK and Graded at ρ_free = 0.25, 0.50, 0.75. Thresh, Random, Soft at 0.50. Report ρ_free and the total share |
  | Ablations (dev) | The six `decomp_*_dev` runs |
  | Exact count (dev) | Selective TopK with SpecRef's total count on each draft. All math hidden plus fixed-count Graded with SpecRef's extra count on each draft. |

  That is 26 dev configs and 46 passes over the dev subset (three seeds for random rules). Among the ablations, fixed rules only vs the same count chosen by entropy goes early, because it holds the mask size fixed and asks only whether the fixed rules pick better positions. Entropy only comes after it. The ρ_SpecRef budget columns stay in the protocol for the final report. At midway the two exact-count runs match SpecRef draft by draft instead of on average.
- **Exact count, why it works.** SpecRef's entropy picks outside the fixed rules are exactly the highest-entropy remaining tokens at that draft's count (same scores, same stable tie-breaking). So full SpecRef is the TopK version of the all-math-hidden exact-count comparison, and the fixed-count Graded run is the Graded version. Both runs assert per draft that they hide exactly SpecRef's count. Fixed-count Graded samples its tokens without replacement, with probability proportional to clip((s − τ_lo)/w, 0, 1), using τ_lo = 0 and w = 1, which is proportional to the score. Ordinary Graded draws each token independently.
- **Shared dev subset: 100 problems** (`data.limit: 100`, `subset_seed: 0`) as the planning size, scaled to measured compute. To change it, edit `limit` in every `m_*`, `exact_*`, and `decomp_*` dev config and rerun `make calibrate`. **These are pilot curves, not a test of RQ2.** Scaling the proposal's power analysis, 100 problems detects differences of roughly 9 to 12 points, and F rests on about 50 wrong drafts, so "F within 3 points" can't be checked at this size. The report says so, and the final report expands the paired sample.
- **Budgets are calibrated once on dev and frozen.** Configs write `auto` for the tuned parameter. `scripts/calibrate_budgets.py` bisects it on the dev subset (expected shares, so it's deterministic) and writes `configs/budgets_dev.yaml`. Graded and Soft use w = 0.2 at midway.
- **Reproducibility fixes** (found by the review, all confirmed in the code): draft and refine select the same problem IDs, and refine reads only its run's rows. Smoke tests use their own cache (`cache_tag: smoke`). Random rules seed each problem from the run seed and the problem ID, instead of restarting one stream per problem. Each run saves per-draft counts, the forward passes actually run, time per problem, Soft's touched share, and a committed `outcomes.csv` for paired tables.
- **Error finders in parallel.** Checker coverage, false alarms, and hand labels of natural errors start as soon as drafts exist (T5). The labels then measure, per run, whether the mask covered the mistake and how often LLaDA repaired a covered mistake (Eq. 3). Arithmetic checks and human reasoning labels measure different things, so both are kept.

## 2026-11-17 (evening)
- **SpecRef hides every number, so we study masking in two arenas.** SpecRef hides the union of three sets: the top 60% of tokens by entropy (ranked over all tokens, Algorithm 1 of Gupta et al., 2026), every token within ±2 positions of a math character, and every token past position 150. We call the last two the fixed rules. A rough check on the 1,319 GSM8K test reference solutions, with a stand-in tokenizer and no Phi-2 drafts yet, found the math window alone hides about 68% of tokens and the full mask about 87%. So "which tokens to hide" means two different things, and we test both:
  - **Selective math** (`specref_expand: false`, `choose_from: all`): every token is a candidate, numbers included. Rules and error finders decide which numbers to hide. The checker and router do their planned job here: hide the suspect numbers, their context, and their dependents. Budgets ρ ∈ {0.15, 0.30, 0.45, ρ_SpecRef} of all tokens. Question: if we hide only the suspect numbers, do we fix as much and break less?
  - **All math hidden** (`specref_expand: true`, `choose_from: non_math`): the fixed rules always apply, and each rule chooses only among the tokens they leave visible, mostly words. The checker and router pick the words of flagged lines, where a wrong operation such as "each" for "in total" lives. The dependents switch has no effect here, since every number is already hidden. Budgets ρ_free ∈ {0.25, 0.50, 0.75, ρ_free,SpecRef}, the share of the visible tokens hidden, and we also report the overall ρ. Question: with every number hidden, does choosing the other tokens better still help?
  - Both arenas are in the plan and in the midway report. Results are never compared across arenas as if their budgets matched. This changes protocol rule 2.
- **RQ3 decomposition on dev, S = 64:** full SpecRef, fixed rules only, TopK 60% only, the fixed rules' token count per draft chosen by entropy, the same count chosen at random (three seeds), and full SpecRef with `. $ %` counted as math characters. Configs are `configs/decomp_*_dev.yaml`, and the table is `specref_decomposition_dev.tex`. Why: SpecRef blames its damage ("refinement tension") on the entropy mask but never tests the fixed rules alone, and a SpecRef author's blog recommends these ablations. It also shows how much room each arena has. Dev keeps test untouched and the cost inside the Modal budget.
- **Math characters:** digits and `+ - * / = × ÷` (`math_chars: strict`). The paper says only "numeric or math-operator characters", and its code link (github.com/misterpawan/specref-eval) is not public, so their exact set is unknown. Our earlier set also counted `.`, `$`, and `%`. That adds about 8 points of masking, mostly from sentence ends. It stays available as `math_chars: with_punct` for the sensitivity run.
- **Measure first:** `scripts/mask_shares.py` reports how much of each split's Phi-2 drafts each part of the mask hides, how many tokens the fixed rules leave visible, and ρ_free,SpecRef. It needs only the drafts, so it runs in T1 before any refine runs.

## 2026-11-17 (afternoon)
- **Overleaf sync:** replaced `git subtree` with `scripts/overleaf_sync.sh`, which 3-way merges against the last synced Overleaf commit (`reports/.overleaf/midway.base`). It works with squash merges, and the Overleaf branch is `main`. Supersedes the subtree note below.
- **Results index:** `results/index.csv` is rebuilt from `results/<run>/` by `make index`, never appended, so three people can't conflict on it and reruns can't leave stale rows. CI checks it is current.
- **Report tables:** `make tables` writes `reports/midway/tables/*.tex` from runs marked `final: true` only, split by dev and test, and stops if two final runs fill one cell. Published comparison numbers live in `docs/reference_results.yaml`. Implements protocol rule 6. No protocol change.
- **Weights & Biases:** optional (`--wandb`), for live progress, a shared dashboard, and per-problem browsing. It is a viewing layer only. Paper numbers and figures come from `results/` through scripts. Keys live in personal logins and the Modal secret `wandb`.
- **Run metadata:** configs now carry `rq`, `score`, `target_share`, and `final`. `metrics.json` adds 95% intervals for A₀, F, and B. The compute log records the run name, so cost is joined per run.

## 2026-11-17
- **Compute:** Google Colab plus Modal (~$30/month free credits). Agents may launch GPU jobs; `modal_app.py` checks the monthly budget first and every job logs GPU time and estimated cost.
- **Scope:** keep every RQ in the plan, no core/stretch labels. Emphasis: RQ1–RQ3, the score sources (entropy, checker, router, LLM judge for reasoning errors), and our refinement rules (Graded, Soft). Response to TA feedback: depth over adding methods.
- **Team:** shared work, no per-person ownership in the repo.
- **Paper:** written in Overleaf. `reports/midway/` syncs two ways with its Overleaf project through Overleaf's Git remote (GitHub Action + `git subtree`).
- **Router labels:** checker-passing lines in wrong drafts are unlabeled (TA: an equation can be right but the step wrong). Hand-labeled natural errors are the main test set.
- **LLM judge:** used to label reasoning errors the checker misses, always with human review of a sample (mentor + TA).
- **K = 4:** LLaDA sampling (temperature > 0) for any K = 4 run, since TopK with greedy decoding repeats the same edit (mentor note).
- **Dependents switch:** hiding dependent numbers is a switch applied to every rule, including entropy rules, so the router doesn't get credit for dependency tracking.
- **Drafting:** Hugging Face `generate` (greedy, 4-bit) instead of vLLM for simplicity. Prompt: `Question: … Answer: Let's think step by step.` SpecRef's exact prompt is not published; record any change here.
- **Midway margins:** use the course template's margins exactly (the proposal lost points for shrinking them).
