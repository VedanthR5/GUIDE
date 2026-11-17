# Decision log

Newest first. Each entry: date, decision, why. Protocol changes must be recorded here.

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
