"""SIMULATION of the delay-alert A/B test. No experiment has been run.

Reviews are random draws from an assumed truth. This checks how the planned analysis behaves; it says
nothing about whether the alert works.

Primary analysis: entered orders that miss their original promised date, in both groups.
Secondary analysis: all entered orders. The alert is assumed to affect only the primary population.
"""
import random
from math import sqrt
from statistics import NormalDist

from ab_design import primary_design

RUNS = 1000
DROP = 0.05
SEED = 42

# Baselines, shares and enrolment from the historical backtest (January to August 2018).
D = primary_design("2018-01-01", drop=DROP)


def two_proportion_test(bad_c, n_c, bad_t, n_t):
    """Treatment minus control: difference, 95% CI and two-sided p-value."""
    p_c, p_t = bad_c / n_c, bad_t / n_t
    diff = p_t - p_c
    half = NormalDist().inv_cdf(0.975) * sqrt(p_c * (1 - p_c) / n_c + p_t * (1 - p_t) / n_t)
    pooled = (bad_c + bad_t) / (n_c + n_t)
    z = diff / sqrt(pooled * (1 - pooled) * (1 / n_c + 1 / n_t))
    return diff, diff - half, diff + half, 2 * NormalDist().cdf(-abs(z))


def one_group(rng, entered, drop):
    """(1-2 stars, reviews) for missed orders, then for all entered orders."""
    missed = rng.binomialvariate(entered, D["share"])  # the alert cannot change this share
    n_missed = rng.binomialvariate(missed, D["reviewed"])
    bad_missed = rng.binomialvariate(n_missed, D["baseline"] - drop)
    n_other = rng.binomialvariate(entered - missed, D["other_reviewed"])
    bad_other = rng.binomialvariate(n_other, D["other_baseline"])
    return (bad_missed, n_missed), (bad_missed + bad_other, n_missed + n_other)


def one_test(rng, drop):
    """Randomise the entered orders 50/50 and run both analyses."""
    control = rng.binomialvariate(D["total"], 0.5)
    c_primary, c_all = one_group(rng, control, 0.0)
    t_primary, t_all = one_group(rng, D["total"] - control, drop)
    return two_proportion_test(*c_primary, *t_primary), two_proportion_test(*c_all, *t_all)


print(f"SIMULATION, not experiment results. {D['total']} entered orders per test, "
      f"{RUNS} repeats, seed {SEED}.")
print(f"Missed share {100 * D['share']:.1f}%. 1-2 stars: missed {100 * D['baseline']:.1f}%, "
      f"other entries {100 * D['other_baseline']:.1f}%.")

for scenario, drop in (("true 5-point drop on missed orders", DROP), ("no effect", 0.0)):
    rng = random.Random(SEED)
    tests = [one_test(rng, drop) for _ in range(RUNS)]
    print()
    print(f"## {scenario}")
    for i, (name, truth) in enumerate((("primary, missed orders", -drop),
                                       ("secondary, all entries", -drop * D["share"]))):
        results = [t[i] for t in tests]
        diff, low, high, p = results[0]
        print(f"{name} (true difference {100 * truth:+.1f} points)")
        print(f"  first run: difference {100 * diff:+.1f}, "
              f"95% CI {100 * low:+.1f} to {100 * high:+.1f}, p = {p:.4f}")
        print(f"  p < 0.05 in {100 * sum(r[3] < 0.05 for r in results) / RUNS:.1f}% of runs")
