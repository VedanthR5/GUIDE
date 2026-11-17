---
title: "GUIDE: Graded Uncertainty for Iterative Diffusion Editing of Language Model Drafts"
document: Project proposal, as submitted
course: CMU 10-423/623/723 Generative AI, Fall 2026
submitted: 2026-11-05 (attempt 3 of 3, on time)
authors:
  - Vedanth Ramanathan (vramanat)
  - Shiva Soundappan (ssoundap)
  - Shyamak Singh (shyamaks)
source_file: "10423_Project_Proposal 4.pdf (4 pages: 3 body + 1 references)"
conversion_notes: >
  Text is verbatim from the submitted PDF. Only PDF artifacts were removed:
  line numbers, end-of-line hyphenation, and column breaks. Equations are
  rewritten in LaTeX. Small-caps method names (TopK, Thresh, Graded, Soft,
  Random) are written in plain text. Bracketed L-numbers give the PDF line
  numbers for each paragraph so citations back to the PDF are exact. The
  PDF is the authoritative version if anything here disagrees with it.
---

# GUIDE: Graded Uncertainty for Iterative Diffusion Editing of Language Model Drafts

Vedanth Ramanathan (vramanat) & Shiva Soundappan (ssoundap) & Shyamak Singh (shyamaks)
10-x23 Generative AI Course Project
November 5, 2026

## 1 Introduction
<!-- PDF lines 1-21 -->

[L2-11] Autoregressive (AR) models generate left to right and cannot revisit mistakes such as "6×8 = 42". Masked diffusion models like LLaDA [Nie et al., 2025] use bidirectional context to revise tokens but can struggle with structure discovery. Speculative Refinement (SpecRef) [Gupta et al., 2026] combines both: Phi-2 drafts, its 60% highest-entropy tokens are masked, and LLaDA-8B-Instruct refills them. At 64 steps, GSM8K accuracy rises from 47.38% to 54.28%, while HumanEval falls from 44.51% to 25.61%: *refinement tension* occurs when edits damage correct tokens.

[L12-21] We test whether better choices of what to hide reduce breaks without losing fixes, when every method hides the same share of the draft. Alongside SpecRef's TopK, we compare thresholds, graded stochastic masks, partial (Soft) masks, and random selection. An arithmetic checker and a learned router trained on Phi-2's own signals can replace entropy with error scores. We evaluate accuracy, fix and break rates, candidate selection, and cost (Figure 1). An exploratory latent editor also tests direct repair from frozen Phi-2 hidden states without LLaDA.

### Figure 1: GUIDE pipeline

Six boxes. Top row, left to right: 1 → 2 → 3. Arrow down from 3 to 4. Bottom row, right to left: 4 → 5 → 6.

| Box | Title | Text |
|---|---|---|
| 1 | Problem | GSM8K, HumanEval, or MBPP |
| 2 | Draft & score | Phi-2 drafts, then entropy, checker, or router scores it |
| 3 | Mask | TopK, Thresh, Graded, Soft, or Random |
| 4 | Refill | LLaDA or small editor fills the masks in S steps, K times |
| 5 | Select | keep one edit or the original draft |
| 6 | Score | accuracy, fixes, breaks, and cost |

Caption: "Figure 1: GUIDE pipeline. Phi-2 drafts and scores tokens by entropy, an arithmetic checker, or a learned router. A masking rule selects positions for LLaDA to refill, and a filter keeps one candidate or the original. We measure fixes, breaks, and cost."

## 2 Dataset / Task
<!-- PDF lines 22-42 -->

[L23-24] **Task.** For problem $x$ and fixed AR draft $d$, produce a revised math solution or Python function $y$.

[L25-34] **Data and models.** GSM8K [Cobbe et al., 2021] (`openai/gsm8k`, 7,473 train, 1,319 test) is primary, since exact numeric answers expose fixes and breaks. We reserve 500 training problems for dev and use the remainder to train the router and latent editor. HumanEval [Chen et al., 2021] (`HumanEval`, 164 tasks) and MBPP [Austin et al., 2021] (`MBPP`, 500 test tasks) show how often editing breaks working code, with EvalPlus [Liu et al., 2023] for stricter tests. MATH-500 [Lightman et al., 2024] is optional. We use Phi-2 and LLaDA-8B-Instruct.

- Links in the PDF: `openai/gsm8k` → https://huggingface.co/datasets/openai/gsm8k ; `HumanEval` → https://huggingface.co/datasets/openai/openai_humaneval ; `MBPP` → https://huggingface.co/datasets/google-research-datasets/mbpp ; Phi-2 → https://huggingface.co/microsoft/phi-2 ; LLaDA-8B-Instruct → https://huggingface.co/GSAI-ML/LLaDA-8B-Instruct

[L35-37] **Metrics.** Let $A_0$ be the share of drafts that are correct, $F$ the share of wrong drafts an edit fixes, and $B$ the share of correct drafts it breaks:

$$A = A_0 + (1 - A_0)F - A_0 B. \tag{1}$$

[L38-42] We report $A$, $F$, and $B$ with 95% intervals, the share of tokens hidden ($\rho$), LLaDA passes ($K$ edits times $S$ steps), and wall-clock time. Math uses final-answer exact match, and code uses pass@1. We build on the official LLaDA and EvalPlus code.

- Links in the PDF: LLaDA → https://github.com/ML-GSAI/LLaDA ; EvalPlus → https://github.com/evalplus/evalplus

## 3 Related Work
<!-- PDF lines 43-68 -->

[L44-51] **Diffusion refinement.** LLaDA [Nie et al., 2025] trains from scratch, while Dream 7B [Ye et al., 2025] adapts Qwen2.5-7B on roughly 580B tokens. ReMDM [Wang et al., 2025a] lets a diffusion model hide and rewrite tokens it already wrote, and Latent Refinement Decoding [Zhu et al., 2025] feeds it blends of predicted tokens and the mask. No prior work has tried graded masking at the point where SpecRef hands the draft from Phi-2 to LLaDA [Gupta et al., 2026].

[L52-57] **Self-correction and selection.** GPT-4 GSM8K accuracy drops from 95.5% to 89.0% after two self-revisions [Huang et al., 2024]. Majority voting can beat likelihood ranking [Wang et al., 2023], program checks aid selection [Toh et al., 2024], and LLM judges prefer low-perplexity text [Wataoka et al., 2024].

[L58-62] **Error location.** High-entropy reasoning tokens tend to be connectives rather than math errors [Wang et al., 2025b]. ProcessBench [Zheng et al., 2025] marks first wrong steps, and small classifiers on a model's hidden states find errors better than its output probabilities [Orgad et al., 2025].

[L63-68] **AR adaptation and latent editing.** LAD [Kuiper et al., 2025] uses LoRA to turn Llama into a diffusion-style model, but its 8B GSM8K score drops from 80% to 44–45%, and LoRA can underperform full fine-tuning on math and code [Biderman et al., 2024]. Our extension instead freezes Phi-2 and trains a separate editor.

## 4 Approach
<!-- PDF lines 69-219 -->

[L70-84] **Baseline: SpecRef replication.** Phi-2 writes greedy drafts (4-bit, vLLM), then rereads each one (a teacher-forced pass) to get each token's entropy $H_i$, scaled to $s_i = H_i / \log|V|$ so it lies between 0 and 1. SpecRef masks the highest-entropy 60%, tokens within two positions of math characters, and everything after position 150. Phi-2 and LLaDA split text into tokens differently, so each LLaDA token takes the highest score of the Phi-2 tokens it overlaps. At each of $S$ steps, LLaDA guesses every hidden token ([M]) and keeps its $|M|/S$ most confident guesses, never changing visible tokens [Nie et al., 2025]. We evaluate $S \in \{1, 8, 16, 32, 64\}$. Replication succeeds if GSM8K lands within 3 points of the paper and code drops similarly, with LLaDA's published 78.6% on GSM8K [ML-GSAI, 2025] as a fallback reference.

[L85-88] **Main method: masking rules.** All rules share drafts, scores, LLaDA, and $S$. TopK masks the highest $k$% of $s_i$ (SpecRef uses $k = 60$). Thresh masks $s_i > \tau$, and Graded independently masks tokens with

$$p_i = \mathrm{clip}\big((s_i - \tau_{\mathrm{lo}})/w,\ 0,\ 1\big). \tag{2}$$

[L89-92] Soft hides tokens only partly, feeding LLaDA the embedding mix $(1 - p_i)\,e(d_i) + p_i\,e([\mathrm{M}])$, so a faint copy of each draft token remains. Similar blends need no refiner retraining [Zhu et al., 2025]. Random masks uniformly.

[L93-105] **Budget control.** On dev, we tune $k$, $\tau$, or $\tau_{\mathrm{lo}}$ (by bisection, with $w \in \{0.1, 0.2, 0.3\}$) so each rule hides, on average, 15%, 30%, or 45% of the draft, or SpecRef's share, counting SpecRef's extra masking around math characters. For Soft, the share hidden is the mean $p_i$. We plot $A$, $F$, and $B$ against $\rho$. TopK versus Thresh shows whether a fixed share or a fixed cutoff works better, Thresh versus Graded whether randomness helps, and each rule versus Random whether entropy helps at all. Two more runs separate which tokens we hide from how many and how strongly. One hides exactly SpecRef's count $n_i$ in each draft, and one runs Soft at fixed strengths of 0.25, 0.5, and 1.0 on Thresh's tokens.

[L106-117] **Arithmetic checker.** We split each draft into lines, where a line is one step of Phi-2's math solution. The checker recomputes every equation, such as "6 × 8 = 42", in Python and flags lines whose result is wrong. It marks a later number as dependent only if it reuses the wrong value or results from an equation that uses it, so a count copied from the question is never touched. It can also repair drafts with no LLaDA, by fixing the result and recomputing its dependents, which shows how much LLaDA adds on mistakes Python can already fix. We report how often it fires on correct drafts, since parsing can fail on units, percentages, and rounding.

[L118-137] **Learned router.** Phi-2 is often confidently wrong, and math tokens are mostly low-entropy [Wang et al., 2025b], so entropy can miss mistakes. The router is a small classifier that gives each line $\ell$ a score $r_\ell$ between 0 and 1 for whether it contains a mistake. It uses only Phi-2. When Phi-2 rereads its draft to compute entropy, we also save each line's mean middle-layer hidden state (PCA-reduced to 128 numbers), its highest and mean entropy, its lowest token probability and top-two gap, its count of numeric tokens, and its position, so the router needs no extra model runs. Hidden states locate errors better than output probabilities [Orgad et al., 2025]. The router is a logistic regression, $r_\ell = \sigma(w^\top x_\ell + b)$, trained with binary cross-entropy on labeled lines and an L2 penalty chosen on dev, where we also check its calibration. Variants drop the hidden states or add the checker's flag, and a small sequence model is the fallback. The router tests whether Phi-2's internal state carries more error signal than its uncertainty. If it only matches the checker, Phi-2's internals add little beyond checking the arithmetic.

[L138-152] **Router labels.** A draft can reach the right answer through a wrong step, so answer correctness and step correctness are separate labels. Every draft gets a right or wrong answer label, but a line gets a label only if we can verify it. A line is positive if the checker finds a wrong equation in it or it holds a practice mistake, and negative if all its equations check out or it comes before a practice mistake. Lines without equations are half-weight negatives in correct drafts. All other lines, including dependent ones, are unlabeled and left out of the loss. We report what share of natural wrong drafts get any label. Since positives come from the checker, the router learns arithmetic mistakes. To test other kinds, two of us label the first wrong line in about 100 natural wrong drafts the checker misses, with a shared subset to measure agreement, for testing only.

[L153-168] **Masking with the router.** A likely-wrong line can still be hard to repair, so scoring and masking are separate. For each selected line, we mask its numbers with two context tokens, as SpecRef does, plus the dependent numbers the checker links to it. Lines are selected by a cutoff, or under Graded with chance $p_\ell = \mathrm{clip}((r_\ell - \tau_{\mathrm{lo}})/w,\ 0,\ 1)$, tuned on dev to the same budgets as the entropy rules. The checker flags far fewer tokens than these budgets, so it would look safer simply by editing less. We report its natural amount and, for the fair comparison, fill the rest of its budget with the most uncertain tokens, calling this checker plus entropy. We also compare hiding only the flagged line with hiding its dependents too. A draft-level classifier on pooled Phi-2 features skips drafts that look correct, compared with skipping the same number of random drafts. The router is GSM8K only, and the code keeps the entropy rules.

[L169-176] **Finding versus fixing.** Knowing which part of an answer is wrong does not mean LLaDA can correct it. Our pipeline has two separate jobs:

1. *Finding:* identify which part of Phi-2's answer contains the mistake.
2. *Fixing:* given that location, LLaDA has to actually repair the answer.

A wrong draft is fixed only if both succeed:

$$F \approx P(E \subseteq M)\, q_{\mathrm{fix}}, \tag{3}$$

[L177-187] where $E$ is the verified mistake, $M$ the set of hidden tokens, $P(E \subseteq M)$ how often the hidden tokens cover the mistake, and $q_{\mathrm{fix}}$ how often LLaDA repairs a covered mistake. Hiding also has a cost. If $b$ is the chance LLaDA breaks a hidden correct token and $n_{\mathrm{fp}}$ is how many we hide, then $B \approx b\, n_{\mathrm{fp}}$. We measure each job alone: for finding, we check how often each score points at the verified mistakes, without LLaDA. For fixing, we hide exactly the verified mistake to get $q_{\mathrm{fix}}$, and random correct tokens to get $b$. If these predict each rule's observed $F$ and $B$, we learn whether finding or fixing holds SpecRef back.

[L188-196] **Candidates and selection.** We run TopK and Graded with $K = 1$ or 4 edits per draft and compare four filters for the final answer: keep every edit, keep an edit only if Phi-2 finds it more likely than the draft by $\delta$, vote over the edits and the draft, or run program checks (Python arithmetic and HumanEval docstring examples). We count the good edits each filter throws away and the bad ones it keeps. Best-of-$N$ drafting and Phi-2 rewriting after the first token Thresh would hide get the same compute.

[L197-215] **Extension: latent refinement of Phi-2 drafts.** We test whether an editor much smaller than the 8B LLaDA can repair drafts using Phi-2's hidden states $H$ for question $x$ and draft $d$, saved during the same reread that gives entropy. A learned projection $P$ shrinks them to width 512, and a four-layer bidirectional transformer reads the whole question and draft, giving $Z = g_\theta(PH)$. Our masking rules choose which Phi-2 tokens may change. At each one, the editor still sees the draft token and chooses in one pass between keeping it and writing a new one, $p(y_i \mid x, d) = (1 - \alpha_i)\,\mathbf{1}\{y_i = d_i\} + \alpha_i\, q_\theta(y_i \mid Z_i)$, with $\alpha_i = 0$ at unchosen positions. Phi-2 stays frozen, and edits are same-length swaps. We train it on non-dev GSM8K solutions paired with copies that have one wrong number or operator, plus unchanged ones. To see whether hidden states help, we compare it with an identical editor on plain token embeddings and with LLaDA at the same $\rho$. We continue only if it raises dev accuracy, $\Delta A = (1 - A_0)F - A_0 B > 0$, under a break-rate limit set before the pilot.

[L216-219] **Contribution type.** We contribute two masking rules (Graded and Soft), an arithmetic checker, a learned router, and an exploratory latent editor, all compared with SpecRef at the same masking budgets.

## 5 Expected Outcomes
<!-- PDF lines 220-230, plus Table 1 -->

[L221-225] Table 1 lists our tests. We expect Graded to lower $B$ relative to TopK at matched $\rho$ with similar $F$. Since never editing gives $B = 0$, we treat accuracy and $(F, B)$ as equally important, and the fixed-count and random runs separate hiding better tokens from simply hiding fewer.

### Table 1

| Question | Experiment | Prediction |
|---|---|---|
| RQ1. Replication | LLaDA alone and SpecRef, $S \in \{1, 8, \dots, 64\}$ | Within 3 points of the paper |
| RQ2. Fewer breaks (primary) | Graded vs. TopK, $K=1$, GSM8K | Lower $B$, $F$ within 3 points, and $A$ no lower |
| RQ3. Why? | Hard-mask rules and the fixed-count run | All beat Random, and Thresh gives most of the gain |
| RQ4. Code | HumanEval(+) and MBPP(+) | A smaller loss, but no gain over the draft |
| RQ5. Selection | {TopK, Graded} × $K \in \{1, 4\}$ × filters | Voting and program checks beat likelihood |
| RQ6. Finding mistakes | Entropy, checker, router, and both, on verified, hand-labeled, and ProcessBench mistakes | The router beats entropy, and checker plus router beats the checker |
| RQ7. Partial hiding | Soft vs. Graded, same $\rho$ | Soft breaks fewer drafts |
| RQ8. Latent refinement | Hidden-state editor vs. embedding editor vs. LLaDA, same $\rho$ | Hidden states repair more |
| RQ9. Finding vs. fixing | Coverage of mistakes, $q_{\mathrm{fix}}$, and $b$, measured separately | They predict each rule's $F$ and $B$, and finding is the bigger limit |
| RQ10. Masking by router | Every score source at the same $\rho$, plus Python repair | The router fixes more than entropy, and LLaDA beats Python repair only beyond arithmetic |

Caption: "Table 1: Research questions, the experiment that answers each, and our prediction. Where it applies, the compared methods use the same drafts and hide the same share of tokens."

[L226-230] **Analysis.** We use paired McNemar tests and bootstrap intervals, averaging seeds per problem [Miller, 2024]. If 10 to 20% of problems change outcome, GSM8K detects 2.4 to 3.4-point differences at 80% power but HumanEval only 6.9 to 9.8, so code claims rest on MBPP.

## 6 Plan, Human Work & AI Use
<!-- PDF lines 231-258 -->

[L232-234] **Human work and AI use.** We will use AI coding assistants only for boilerplate and plotting code, which we review and log.

[L235-248] **Roles and milestones.** Vedanth leads replication, evaluation, and finding-versus-fixing (RQ1, RQ9). Shiva leads masking, calibration, and infilling (RQ2–4, RQ7), and Shyamak leads selection, the checker, the router, and the latent editor (RQ5, RQ6, RQ8, RQ10). Vedanth and Shiva co-develop infilling, and another member reproduces results. Drafts and the scorer are due by Nov 9; LLaDA baselines by Nov 13; and SpecRef, the checker, and line labels by Nov 18, with the 100 hand labels split among all three of us. The Nov 20 midway report includes replication, a five-rule dev pilot, and draft tables. Dev curves, trained router, and latent-editor go/no-go follow by Nov 25, and final runs by Dec 1. We budget 145 GPU-hours, 14 provisionally for the latent pilot, to be revised after profiling.

[L249-258] **Risks and fallbacks.** If our replication misses SpecRef's GSM8K number by more than 3 points, we report the gap and run the study on our own replication. If the checker covers too few mistakes or our rules work poorly, we switch to an LLM judge that marks the first wrong line and chooses between edits. We validate it against our hand labels and pick a model family different from Phi-2 and LLaDA, since judges favor familiar text [Wataoka et al., 2024]. If compute runs short, we cut MATH-500 first, then the $K = 4$ runs, the fixed-strength Soft runs, and the extension.

## References
<!-- PDF lines 259-320 -->

1. Jacob Austin et al. Program synthesis with large language models. *arXiv preprint arXiv:2108.07732*, 2021.
2. Dan Biderman et al. LoRA learns less and forgets less. *Transactions on Machine Learning Research*, 2024.
3. Mark Chen et al. Evaluating large language models trained on code. *arXiv preprint arXiv:2107.03374*, 2021.
4. Karl Cobbe et al. Training verifiers to solve math word problems. *arXiv preprint arXiv:2110.14168*, 2021.
5. Aditi Gupta, Neel Mishra, Kushagra Trivedi, and Pawan Kumar. Speculative refinement: A hybrid autoregressive diffusion decoding strategy and its behavior across benchmarks. *arXiv preprint arXiv:2606.27474*, 2026.
6. Jie Huang, Xinyun Chen, Swaroop Mishra, Huaixiu Steven Zheng, Adams Wei Yu, Xinying Song, and Denny Zhou. Large language models cannot self-correct reasoning yet. In *International Conference on Learning Representations*, 2024.
7. Ruurd Kuiper, Lars de Groot, Bram van Es, Maarten van Smeden, and Ayoub Bagheri. LAD: LoRA-adapted diffusion. In *Proceedings of EMNLP 2025: System Demonstrations*, 2025.
8. Hunter Lightman et al. Let's verify step by step. In *International Conference on Learning Representations*, 2024.
9. Jiawei Liu, Chunqiu Steven Xia, Yuyao Wang, and Lingming Zhang. Is your code generated by ChatGPT really correct? rigorous evaluation of large language models for code generation. In *Advances in Neural Information Processing Systems*, 2023.
10. Evan Miller. Adding error bars to evals: A statistical approach to language model evaluations. *arXiv preprint arXiv:2411.00640*, 2024.
11. ML-GSAI. LLaDA evaluation guide (EVAL.md). https://github.com/ML-GSAI/LLaDA/blob/main/EVAL.md, 2025. Accessed November 2026.
12. Shen Nie, Fengqi Zhu, Zebin You, Xiaolu Zhang, Jingyang Ou, Jun Hu, Jun Zhou, Yankai Lin, Ji-Rong Wen, and Chongxuan Li. Large language diffusion models. *arXiv preprint arXiv:2502.09992*, 2025.
13. Hadas Orgad et al. LLMs know more than they show: On the intrinsic representation of LLM hallucinations. In *International Conference on Learning Representations*, 2025.
14. Vernon Y. H. Toh, Deepanway Ghosal, and Soujanya Poria. Not all votes count! programs as verifiers improve self-consistency of language models for math reasoning. *arXiv preprint*, 2024.
15. Guanghan Wang, Yair Schiff, Subham Sekhar Sahoo, and Volodymyr Kuleshov. Remasking discrete diffusion models with inference-time scaling. *arXiv preprint arXiv:2503.00307*, 2025a.
16. Shenzhi Wang et al. Beyond the 80/20 rule: High-entropy minority tokens drive effective reinforcement learning for LLM reasoning. In *Advances in Neural Information Processing Systems*, 2025b.
17. Xuezhi Wang, Jason Wei, Dale Schuurmans, Quoc Le, Ed Chi, Sharan Narang, Aakanksha Chowdhery, and Denny Zhou. Self-consistency improves chain of thought reasoning in language models. In *International Conference on Learning Representations*, 2023.
18. Koki Wataoka, Tsubasa Takahashi, and Ryokan Ri. Self-preference bias in LLM-as-a-judge. *arXiv preprint arXiv:2410.21819*, 2024.
19. Jiacheng Ye et al. Dream 7B: Diffusion large language models. *arXiv preprint arXiv:2508.15487*, 2025.
20. Chujie Zheng et al. ProcessBench: Identifying process errors in mathematical reasoning. In *Proceedings of the Annual Meeting of the Association for Computational Linguistics*, 2025.
21. Qinglin Zhu, Yizhen Yao, Runcong Zhao, Yanzheng Xiang, Amrutha Saseendran, Chen Jin, Philip Teare, Bin Liang, Yulan He, and Lin Gui. Latent refinement decoding: Enhancing diffusion-based language models by refining belief states. *arXiv preprint arXiv:2510.11052*, 2025.

## Appendix for agents: quick index (not part of the submitted text)

| Concept | Where defined |
|---|---|
| $A$, $A_0$, $F$, $B$ | Eq. 1, §2 Metrics |
| $s_i$ (normalized entropy) | §4 Baseline |
| SpecRef extra masking (±2 around math chars, all after position 150) | §4 Baseline |
| TopK, Thresh, Graded, Soft, Random | §4 Main method, Eq. 2 |
| Budgets $\rho \in \{0.15, 0.30, 0.45, \rho_{\text{SpecRef}}\}$ | §4 Budget control |
| Line, dependent number, Python repair | §4 Arithmetic checker |
| Router $r_\ell$, features, loss | §4 Learned router |
| Line labels (positive, negative, half-weight, unlabeled) | §4 Router labels |
| Checker plus entropy, dependents switch, skip classifier | §4 Masking with the router |
| $P(E \subseteq M)$, $q_{\text{fix}}$, $b$, $n_{\text{fp}}$ | Eq. 3, §4 Finding versus fixing |
| $K$, filters, $\delta$, best-of-N | §4 Candidates and selection |
| Latent editor $P$, $g_\theta$, $\alpha_i$, $q_\theta$, $\Delta A$ | §4 Extension |
| RQ1–RQ10 | Table 1 |
| Owners and dates | §6 Roles and milestones |
