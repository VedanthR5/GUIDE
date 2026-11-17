import numpy as np

from guide import mask as M


def test_topk_count():
    s = np.linspace(0, 1, 10)
    m = M.topk(s, 0.6)
    assert m.sum() == 6 and m[-1] and not m[0]


def test_graded_probs_eq2():
    p = M.graded_probs(np.array([0.0, 0.3, 0.5, 0.9]), tau_lo=0.3, w=0.4)
    assert np.allclose(p, [0.0, 0.0, 0.5, 1.0])


def test_specref_expand_window_and_cutoff():
    toks = ["a"] * 5 + ["7"] + ["b"] * 200
    m = M.specref_expand(np.zeros(206, dtype=bool), toks, window=2, position_cutoff=150)
    assert m[3:8].all() and not m[2] and not m[8] and m[150:].all()
    m2 = M.specref_expand(np.zeros(206, dtype=bool), toks, position_cutoff=None)
    assert not m2[150:].any()


def test_bisection_hits_budget():
    rng = np.random.default_rng(0)
    drafts = [rng.random(100) for _ in range(50)]
    target = 0.30
    tau = M.bisect_param(lambda t: M.masked_share([M.thresh(s, t) for s in drafts]), target, 0.0, 1.0, increasing=False)
    assert abs(M.masked_share([M.thresh(s, tau) for s in drafts]) - target) < 0.01


def test_fixed_count_graded():
    rng = np.random.default_rng(0)
    m = M.fixed_count(np.linspace(0, 1, 20), 5, "graded", rng, tau_lo=0.2, w=0.5)
    assert m.sum() == 5


def test_math_chars_strict_by_default_and_punct_optional():
    toks = ["Total", " cost", ".", " It", " was", " fine", " then", " more", " words"]
    zero = np.zeros(len(toks), dtype=bool)
    assert not M.specref_expand(zero, toks, position_cutoff=None).any()  # "." is not math by default
    m = M.specref_expand(zero, toks, position_cutoff=None, math_chars=M.MATH_CHAR_SETS["with_punct"])
    assert m[0:5].all() and not m[5:].any()


def test_math_window_can_be_turned_off_alone():
    toks = ["7"] + ["a"] * 199
    m = M.specref_expand(np.zeros(200, dtype=bool), toks, position_cutoff=150, math=False)
    assert not m[:150].any() and m[150:].all()


def test_fixed_count_random_hides_exact_count():
    m = M.fixed_count(np.linspace(0, 1, 30), 12, "random", np.random.default_rng(1))
    assert m.sum() == 12


def test_share_breakdown_parts_and_union():
    toks = ["a"] * 10 + ["5"] + ["b"] * 9
    scores = np.zeros(20)
    scores[:4] = 1.0  # TopK 20% picks the first four tokens
    b = M.share_breakdown(scores, toks, k=0.2, position_cutoff=150)
    assert b["topk_alone"] == 0.2 and b["math_window"] == 0.25 and b["tail"] == 0.0
    assert b["fixed_rules"] == 0.25 and b["specref"] == 0.45
