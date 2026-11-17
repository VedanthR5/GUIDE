import numpy as np

from guide.evaluate import check_eq1, fix_break, mcnemar_exact


def test_fix_break_and_eq1():
    before = np.array([1, 1, 1, 1, 0, 0, 0, 0, 0, 0])
    after = np.array([1, 1, 1, 0, 1, 1, 0, 0, 0, 0.5])
    fb = fix_break(before, after)
    assert fb.a0 == 0.4 and abs(fb.break_rate - 0.25) < 1e-12 and abs(fb.fix_rate - 2.5 / 6) < 1e-12
    assert check_eq1(fb)


def test_mcnemar():
    r = mcnemar_exact(np.array([0] * 10 + [1] * 5), np.array([1] * 10 + [1] * 5))
    assert r["n01"] == 10 and r["p"] < 0.01
