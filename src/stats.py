"""Statistics for the paired A/B design. No scipy: math.comb + numpy only.

Exact McNemar for paired binary outcomes: on the discordant pairs only
(b_A=1,b_B=0 vs b_A=0,b_B=1), under H0 the count of one type is
Binomial(n_discordant, 0.5). Two-sided exact p from the binomial tail.

bootstrap_ci: percentile CI for a mean rate over paired trial records.

percent_agreement + cohens_kappa for the human blind panel.
"""

import math

import numpy as np


# ----------------------------------------------------------------- McNemar

def mcnemar_exact(b, c):
    """Exact two-sided McNemar p-value.

    b: pairs where condition A scored 1 and B scored 0.
    c: pairs where condition A scored 0 and B scored 1.
    Returns (n_discordant, p_exact). n=0 -> p=1.0.
    """
    n = b + c
    if n == 0:
        return 0, 1.0
    k = min(b, c)
    # P(X <= k) + P(X >= n-k) for X ~ Bin(n, 0.5); symmetric, so 2*lower
    # tail, capped at 1. Includes both tails exactly at the median.
    lower = sum(math.comb(n, i) for i in range(0, k + 1)) * (0.5 ** n)
    p = min(1.0, 2.0 * lower)
    return n, p


def paired_rows(rows_a, rows_b, key, pred):
    """Join A/B trial records on `key` and apply `pred` to each response."""
    a_by = {r[key]: r for r in rows_a}
    b_by = {r[key]: r for r in rows_b}
    out = []
    for k in sorted(set(a_by) & set(b_by)):
        out.append((pred(a_by[k]), pred(b_by[k])))
    return out


def mcnemar_from_binary_pairs(pairs):
    """pairs: iterable of (a_binary, b_binary)."""
    b = sum(1 for a, bb in pairs if a and not bb)
    c = sum(1 for a, bb in pairs if bb and not a)
    return mcnemar_exact(b, c)


# ----------------------------------------------------------------- bootstrap

def bootstrap_ci(values, statistic=None, n=2000, alpha=0.05, seed=0):
    """Percentile bootstrap CI for a statistic over resampled values.

    Default statistic is the mean. n=2000 is plenty for a blog post.
    """
    if statistic is None:
        statistic = np.mean
    vals = np.asarray(list(values), dtype=float)
    if vals.size == 0:
        return (float("nan"), float("nan"))
    if vals.size == 1:
        v = float(vals[0])
        return (v, v)
    rng = np.random.default_rng(seed)
    stats = np.empty(n, dtype=float)
    m = vals.size
    for i in range(n):
        stats[i] = statistic(rng.choice(vals, size=m, replace=True))
    lo = float(np.quantile(stats, alpha / 2.0))
    hi = float(np.quantile(stats, 1.0 - alpha / 2.0))
    return (lo, hi)


# -------------------------------------------------------------- panel rater

def percent_agreement(labels_a, labels_b):
    a, b = list(labels_a), list(labels_b)
    if not a:
        return float("nan")
    return sum(1 for x, y in zip(a, b) if x == y) / len(a)


def cohens_kappa(labels_a, labels_b):
    """Cohen's kappa between two raters on shared categories."""
    a, b = list(labels_a), list(labels_b)
    if len(a) != len(b) or not a:
        return float("nan")
    cats = sorted(set(a) | set(b))
    n = len(a)
    po = percent_agreement(a, b)
    pe = 0.0
    for c in cats:
        pa = sum(1 for x in a if x == c) / n
        pb = sum(1 for x in b if x == c) / n
        pe += pa * pb
    if pe == 1.0:
        return 1.0 if po == 1.0 else float("nan")
    return (po - pe) / (1.0 - pe)
