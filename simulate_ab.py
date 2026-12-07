"""SIMULATION of the delay-alert A/B test. No experiment has been run.

Reviews are random draws from an assumed truth. This checks how the planned analysis behaves; it says
nothing about whether the alert works.
"""
import random
from math import sqrt
from statistics import NormalDist

import duckdb

ORDERS = 3100
RUNS = 1000
DROP = 0.05
SEED = 42

con = duckdb.connect("olist.duckdb", read_only=True)

# Real baseline for late orders: share of 1-2 stars among reviewed, and share reviewed.
late_bad, late_reviewed = con.execute("""
WITH r AS (
    SELECT order_id, review_score FROM order_reviews
    QUALIFY row_number() OVER (
        PARTITION BY order_id ORDER BY review_answer_timestamp DESC, review_id) = 1
)
SELECT avg((r.review_score <= 2)::INT), count(r.review_score) / count(*)
FROM orders o LEFT JOIN r USING (order_id)
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date::DATE > o.order_estimated_delivery_date::DATE
""").fetchone()

BASELINES = {
    "late orders": (late_bad, late_reviewed),
    # From ab_design.py (threshold 50%, January to August 2018): everyone the trigger would enrol.
    "all orders entering the test": (0.431, 0.979),
}


def two_proportion_test(bad_c, n_c, bad_t, n_t):
    """Treatment minus control: difference, 95% CI and two-sided p-value."""
    p_c, p_t = bad_c / n_c, bad_t / n_t
    diff = p_t - p_c
    half = NormalDist().inv_cdf(0.975) * sqrt(p_c * (1 - p_c) / n_c + p_t * (1 - p_t) / n_t)
    pooled = (bad_c + bad_t) / (n_c + n_t)
    z = diff / sqrt(pooled * (1 - pooled) * (1 / n_c + 1 / n_t))
    return diff, diff - half, diff + half, 2 * NormalDist().cdf(-abs(z))


def one_test(rng, baseline, reviewed, drop):
    """Randomise the orders 50/50, draw who reviews and who gives 1-2 stars, then analyse."""
    control = rng.binomialvariate(ORDERS, 0.5)
    n_c = rng.binomialvariate(control, reviewed)
    n_t = rng.binomialvariate(ORDERS - control, reviewed)
    bad_c = rng.binomialvariate(n_c, baseline)
    bad_t = rng.binomialvariate(n_t, baseline - drop)
    return two_proportion_test(bad_c, n_c, bad_t, n_t)


def diluted():
    """Extra case: the alert helps only parcels that end up late (52% of entries, ab_design.py)."""
    baseline, reviewed = BASELINES["all orders entering the test"]
    rng = random.Random(SEED)
    results = [one_test(rng, baseline, reviewed, DROP * 0.52) for _ in range(RUNS)]
    print()
    print(f"## 5-point drop for late parcels only ({100 * DROP * 0.52:.1f} points across all entries)")
    print(f"  p < 0.05 in {100 * sum(r[3] < 0.05 for r in results) / RUNS:.1f}% of runs")


print(f"SIMULATION, not experiment results. {ORDERS} orders per test, {RUNS} repeats, seed {SEED}.")
for name, (baseline, reviewed) in BASELINES.items():
    print(f"\n## Baseline: {name}, {100 * baseline:.1f}% 1-2 stars, {100 * reviewed:.1f}% reviewed")
    for scenario, drop in (("true 5-point drop", DROP), ("no effect", 0.0)):
        rng = random.Random(SEED)
        results = [one_test(rng, baseline, reviewed, drop) for _ in range(RUNS)]
        diff, low, high, p = results[0]
        diffs = sorted(r[0] for r in results)
        print(f"\n{scenario}")
        print(f"  first run: difference {100 * diff:+.1f} points, "
              f"95% CI {100 * low:+.1f} to {100 * high:+.1f}, p = {p:.4f}")
        print(f"  p < 0.05 in {100 * sum(r[3] < 0.05 for r in results) / RUNS:.1f}% of runs "
              f"(lower with alert: {sum(r[3] < 0.05 and r[0] < 0 for r in results)}, "
              f"higher with alert: {sum(r[3] < 0.05 and r[0] > 0 for r in results)})")
        print(f"  CI contains the true difference in "
              f"{100 * sum(r[1] <= -drop <= r[2] for r in results) / RUNS:.1f}% of runs")
        print(f"  middle 95% of estimates: {100 * diffs[int(0.025 * RUNS)]:+.1f} to "
              f"{100 * diffs[int(0.975 * RUNS) - 1]:+.1f} points")

diluted()
