# Decision log

Newest first. Each entry: date, decision, why. Protocol changes must be recorded here.

## 2026-11-17 (evening)
- **SpecRef's fixed rules are a study factor, not part of every mask.** SpecRef hides the union of three sets: the top 60% of tokens by entropy (ranked over all tokens, Algorithm 1 of Gupta et al., 2026), every token within ±2 positions of a math character, and every token past position 150. A rough check on the 1,319 GSM8K test reference solutions found the math window alone hides about 68% of tokens and the full mask about 87%. That check used a stand-in tokenizer and no Phi-2 drafts yet. With the fixed rules on, ρ = 0.15, 0.30, and 0.45 can't be reached, and a rule would only choose among the last 10 to 30% of tokens.
  - Fixed rules **on**: the RQ1 replication, and the RQ3 decomposition below.
  - Fixed rules **off** (`specref_expand: false`): the budget curves at ρ ∈ {0.15, 0.30, 0.45, ρ_SpecRef} for every masking rule and every score source. Here a score source has to find the wrong number itself. ρ_SpecRef is the mean share of the full SpecRef mask on that split, measured by `scripts/mask_shares.py`.
  - This changes protocol rule 2.
- **RQ3 decomposition on dev, S = 64:** full SpecRef, fixed rules only, TopK 60% only, the fixed rules' token count per draft chosen by entropy, the same count chosen at random (three seeds), and full SpecRef with `. $ %` counted as math characters. Configs are `configs/decomp_*_dev.yaml`, and the table is `specref_decomposition_dev.tex`. Why: SpecRef blames its damage ("refinement tension") on the entropy mask but never tests the fixed rules alone, and a SpecRef author's blog recommends these ablations. Dev keeps test untouched and the cost inside the Modal budget.
- **Math characters:** digits and `+ - * / = × ÷` (`math_chars: strict`). The paper says only "numeric or math-operator characters", and its code link (github.com/misterpawan/specref-eval) is not public, so their exact set is unknown. Our earlier set also counted `.`, `$`, and `%`. That adds about 8 points of masking, mostly from sentence ends. It stays available as `math_chars: with_punct` for the sensitivity run.
- **Main arena: fixed rules off.** Our methods choose which tokens to hide, numbers included. The checker and router keep their planned job: hide the suspect numbers, their context, and their dependents, instead of every number. The one-line framing: SpecRef hides every number, and we test whether hiding only the suspect ones fixes as much while breaking less. This needs no rewrite of the plan.
- **Non-math arena (fixed rules on, rules choose only among non-math tokens): decided by a dev gate, not now.** After the decomposition runs, compare `decomp_specref_dev` with `decomp_fixed_only_dev` using the paired exact McNemar test (`evaluate.mcnemar_exact`). If p < 0.05 and full SpecRef is more accurate, the non-math choice matters, and we add a small non-math arm for the final report: TopK, Graded, and checker-flagged line words at two shares of the non-math tokens, on dev, about 6 runs. Otherwise we drop it and report that choosing non-math tokens adds little beyond the fixed rules. Why a gate: doing both arenas in full doubles the runs, which doesn't fit the Modal budget, and the non-math arm needs new code and a rewritten plan.
- **Measure first:** `scripts/mask_shares.py` reports how much of each split's Phi-2 drafts each part of the mask hides. It needs only the drafts, so it runs in T1 before any refine runs.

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
