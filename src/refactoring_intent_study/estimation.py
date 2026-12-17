"""Stratified SRSWOR. Exact intervals are projections of a simultaneous
confidence set for the three finite totals, conservative even at boundaries.
Design SEs use the FPC and Taylor linearization for ratios. Zero estimated
variance on a constant sample does not imply a census.
"""
from __future__ import annotations

from collections import Counter
from math import comb, sqrt

STRATA = "ABC"
POSITIVE = {"strict": {"explicit"}, "broad": {"explicit", "implicit", "mixed"}}


def hypergeom_upper(N: int, n: int, t: int = 0, alpha: float = .05) -> int:
    """Largest K with P_K(X <= t) >= alpha. For t=0 use C(N-K,n)/C(N,n)."""
    if not 0 <= t <= n <= N or not 0 < alpha < 1:
        raise ValueError("Parâmetros hipergeométricos inválidos")
    lo, hi = t, N - n + t
    denominator = comb(N, n)
    while lo < hi:
        K = (lo + hi + 1) // 2
        mass = sum(comb(K, j) * comb(N - K, n - j)
                   for j in range(max(0, n + K - N), t + 1))
        if mass / denominator >= alpha:
            lo = K
        else:
            hi = K - 1
    return lo


def _ratio(a, b):
    return a / b if b else None


def _recall_range(hit_lo, hit_hi, miss_lo, miss_hi):
    # Project onto populations with at least one positive case.
    if hit_hi + miss_hi == 0:
        return None
    return [hit_lo / (hit_lo + miss_hi) if miss_hi else 1.,
            hit_hi / (hit_hi + miss_lo) if hit_hi else 0.]


def _stratum(N, n, t, tail):
    p = _ratio(t, n)
    fpc = 1 - n / N if N else 0.
    variance = 0. if n == N else None
    if n > 1:
        variance = N**2 * fpc * p * (1 - p) / (n - 1)
    return {
        "N_h": N, "n_h": n, "t_h": t, "fpc": fpc, "prevalence": p,
        "ht": N * t / n if n else 0., "variance_ht": variance,
        "zero_upper_95": hypergeom_upper(N, n) if n and not t else None,
        "simultaneous_95ci": [N - hypergeom_upper(N, n, n - t, tail),
                              hypergeom_upper(N, n, t, tail)],
    }


def _sum_variance(stats, group):
    values = [stats[h]["variance_ht"] for h in group]
    return None if None in values else sum(values)


def estimate(labels, N, scope, unclear_positive=False):
    """HT total and precision (known denominator), Hájek ratio of HT totals for recall."""
    positive = POSITIVE[scope] | ({"unclear"} if unclear_positive else set())
    tail = .05 / (2 * max(1, sum(len(labels[h]) < N[h] for h in STRATA)))
    stats = {h: _stratum(N[h], len(labels[h]), sum(y in positive for y in labels[h]), tail)
             for h in STRATA}
    total = sum(s["ht"] for s in stats.values())
    variance = _sum_variance(stats, STRATA)

    def interval(group):
        return [sum(stats[h]["simultaneous_95ci"][i] for h in group) for i in (0, 1)]

    result = {
        "scope": scope, "unclear_as": "positive" if unclear_positive else "negative",
        "N_by_stratum": N, "strata": stats,
        "n_unclear_by_stratum": {h: labels[h].count("unclear") for h in STRATA},
        "positive_prevalence_by_stratum": {h: s["prevalence"] for h, s in stats.items()},
        "estimated_relevant_count_by_stratum": {h: s["ht"] for h, s in stats.items()},
        "total_ht": total, "total_ht_95ci": interval(STRATA),
        "total_ht_se": sqrt(variance) if variance is not None else None,
    }
    for hit, miss, precision, recall in [
        ("A", "BC", "baseline_precision", "baseline_recall"),
        ("AB", "C", "expanded_precision_A_plus_B", "expanded_recall_A_plus_B"),
    ]:
        denom = sum(N[h] for h in hit)
        num = sum(stats[h]["ht"] for h in hit)
        v_hit, v_miss = _sum_variance(stats, hit), _sum_variance(stats, miss)
        result[precision] = _ratio(num, denom)
        result[precision + "_95ci"] = [x / denom for x in interval(hit)] if denom else None
        result[precision + "_se"] = _ratio(sqrt(v_hit), denom) if v_hit is not None else None
        r = result[recall] = _ratio(num, total)
        result[recall + "_95ci"] = _recall_range(*interval(hit), *interval(miss))
        result[recall + "_se"] = (sqrt((1-r)**2 * v_hit + r**2 * v_miss) / total
                                  if total and variance is not None else None)
    result["miss_rate"] = 1 - result["baseline_recall"] if total else None
    return result


def sensitivity(low, high):
    """Allow discordant assignments of unclear inside vs outside each filter."""
    bounds = {"positive_prevalence_lower_by_stratum": low["positive_prevalence_by_stratum"],
              "positive_prevalence_upper_by_stratum": high["positive_prevalence_by_stratum"]}
    for metric, hit, miss in [("baseline_recall", "A", "BC"), ("expanded_recall_A_plus_B", "AB", "C")]:
        limits = _recall_range(*(sum(report["strata"][h]["ht"] for h in group)
                                 for group in (hit, miss) for report in (low, high)))
        bounds[metric + "_lower_bound"], bounds[metric + "_upper_bound"] = limits or [None, None]
    return bounds


def agreement(pairs, labels):
    """Two independent raters, nominal categories fixed a priori, unweighted sample."""
    n = len(pairs)
    if not n:
        raise ValueError("Nenhum par rotulado.")
    a, b = Counter(x for x, _ in pairs), Counter(y for _, y in pairs)
    observed = sum(x == y for x, y in pairs) / n
    expected = sum(a[k] * b[k] for k in labels) / n**2
    pooled = [(a[k] + b[k]) / (2 * n) for k in labels]
    chance = sum(p * (1 - p) for p in pooled) / (len(labels) - 1)
    counts = Counter(pairs)
    return {
        "n_common": n, "raw_agreement": observed, "labels": labels,
        "cohen_kappa": _ratio(observed - expected, 1 - expected),
        "gwet_ac1": (observed - chance) / (1 - chance),
        "confusion_matrix": {x: {y: counts[x, y] for y in labels} for x in labels},
    }
