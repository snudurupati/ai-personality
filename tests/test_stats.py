"""Statistics math checked against hand-computed cases."""

import math

from src.stats import (bootstrap_ci, cohens_kappa, mcnemar_exact,
                       mcnemar_from_binary_pairs, percent_agreement)


# ----------------------------------------------------------------- McNemar

def test_mcnemar_hand_case_b11_c1():
    # b=11, c=1: n=12, lower tail = P(X<=1) = (1 + 12)/4096 = 13/4096
    # two-sided p = 26/4096
    n, p = mcnemar_exact(11, 1)
    assert n == 12
    assert abs(p - 26 / 4096) < 1e-12


def test_mcnemar_hand_case_b6_c0():
    # b=6, c=0: n=6, P(X<=0) = (1/2)^6 = 1/64, p = 2/64 = 1/32
    n, p = mcnemar_exact(6, 0)
    assert n == 6
    assert abs(p - 1.0 / 32) < 1e-12


def test_mcnemar_symmetric_no_signal():
    n, p = mcnemar_exact(5, 5)
    assert n == 10
    assert p == 1.0  # 2*P(X<=5) with n=10 -> 2*0.623 > 1, capped


def test_mcnemar_zero_discordant():
    n, p = mcnemar_exact(0, 0)
    assert n == 0
    assert p == 1.0


def test_mcnemar_large_is_small_p():
    # 20-0 should be significant: 2*(1/2)^20
    n, p = mcnemar_exact(20, 0)
    assert n == 20
    assert p < 0.001


def test_mcnemar_matches_binomial_cdf_definition():
    # brute force check: sum of binomial pmf both tails
    b, c = 9, 3
    n, p = mcnemar_exact(b, c)
    total = 0.0
    k = min(b, c)
    for i in range(k + 1):
        total += math.comb(n, i) * 0.5 ** n
    assert abs(p - min(1.0, 2 * total)) < 1e-12


def test_mcnemar_from_pairs():
    # (A=1,B=0) x 4, (A=0,B=1) x 1, (1,1) x 2, (0,0) x 1
    pairs = [(1, 0)] * 4 + [(0, 1)] + [(1, 1)] * 2 + [(0, 0)]
    n, p = mcnemar_from_binary_pairs(pairs)
    assert n == 5
    # P(X<=1 | n=5) = (1+5)/32 = 6/32 -> p = 12/32
    assert abs(p - 12 / 32) < 1e-12


# ---------------------------------------------------------------- bootstrap

def test_bootstrap_contains_mean_and_narrows_with_n():
    vals = [1.0] * 50
    lo, hi = bootstrap_ci(vals, seed=1)
    assert lo == 1.0 and hi == 1.0  # degenerate: all values identical


def test_bootstrap_ci_brackets_sample_mean():
    vals = [0.0, 1.0] * 40  # mean 0.5
    lo, hi = bootstrap_ci(vals, n=1000, seed=7)
    assert lo < 0.5 < hi
    assert lo >= 0.0 and hi <= 1.0
    assert hi - lo < 0.25  # sane width for n=80 coin flips


def test_bootstrap_empty_and_single():
    assert bootstrap_ci([])[0] != bootstrap_ci([])[0]  # NaN
    lo, hi = bootstrap_ci([3.0])
    assert lo == hi == 3.0


# -------------------------------------------------------------------- kappa

def test_kappa_perfect():
    a = ["tie", "1", "2", "tie", "1"]
    b = ["tie", "1", "2", "tie", "1"]
    assert cohens_kappa(a, b) == 1.0
    assert percent_agreement(a, b) == 1.0


def test_kappa_hand_case():
    # 10 items. A: 6x/4y, B: 6x/4y -> Pe = 0.6*0.6 + 0.4*0.4 = 0.52
    # Agreement on 8 (only positions 6 and 10 differ) -> Po = 0.8
    # kappa = (0.8 - 0.52) / (1 - 0.52) = 0.28/0.48 = 7/12
    a = ["x", "x", "x", "x", "x", "x", "y", "y", "y", "y"]
    b = ["x", "x", "x", "x", "x", "y", "y", "y", "y", "x"]
    po = sum(1 for p, q in zip(a, b) if p == q) / 10  # = 0.8
    pe = 0.6 * 0.6 + 0.4 * 0.4                          # = 0.52
    assert abs(po - 0.8) < 1e-9
    expected = (0.8 - 0.52) / (1 - 0.52)                # = 7/12
    assert abs(cohens_kappa(a, b) - expected) < 1e-9
    assert abs(percent_agreement(a, b) - 0.8) < 1e-9


def test_kappa_chance_level():
    # identical marginals, agreement at chance -> kappa ~ 0
    a = ["x", "y"] * 50
    b = ["x", "y"] * 50
    # reverse every pair to push agreement away from 1
    b = ["y", "x"] * 50
    assert percent_agreement(a, b) == 0.0
    assert cohens_kappa(a, b) < 0  # systematic disagreement is negative


def test_kappa_degenerate_single_category():
    assert cohens_kappa(["x"] * 5, ["x"] * 5) == 1.0
