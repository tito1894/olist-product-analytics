"""Phase 7: backtest the delay-alert trigger, size the A/B test and size the recommendations.

No experiment has been run. Everything here is computed from historical orders.

Trigger: a parcel in transit enters on the first day when, among past parcels on the same route that
were also still in transit after that many days, at least `threshold` took longer than this parcel
can afford. Route history comes only from orders delivered before the test period.
"""
from bisect import bisect_right
from collections import defaultdict
from math import ceil, sqrt
from statistics import NormalDist

import duckdb

con = duckdb.connect("olist.duckdb", read_only=True)

orders = con.execute("""
WITH r AS (
    SELECT order_id, review_score FROM order_reviews
    QUALIFY row_number() OVER (
        PARTITION BY order_id ORDER BY review_answer_timestamp DESC, review_id) = 1
),
i AS (SELECT order_id, arg_min(seller_id, order_item_id) AS seller_id FROM order_items GROUP BY 1)
SELECT o.order_purchase_timestamp::DATE AS bought,
       s.seller_state || '>' || c.customer_state AS route,
       c.customer_state AS state,
       o.order_delivered_carrier_date::DATE AS shipped,
       CASE WHEN o.order_status = 'delivered' THEN o.order_delivered_customer_date::DATE END,
       o.order_estimated_delivery_date::DATE AS promised,
       r.review_score
FROM orders o
JOIN i USING (order_id)
JOIN sellers s USING (seller_id)
JOIN customers c USING (customer_id)
LEFT JOIN r USING (order_id)
WHERE o.order_delivered_carrier_date IS NOT NULL
  AND o.order_status IN ('delivered', 'shipped', 'canceled')
""").fetchall()

END = "2018-08-31"
THRESHOLDS = (0.3, 0.5, 0.7)


def backtest(start, threshold):
    """Flagged orders in the test period, as (days of warning, late, delivered, score)."""
    history, by_state = defaultdict(list), defaultdict(list)
    for bought, route, state, shipped, delivered, _, _ in orders:
        if delivered and str(delivered) < start and delivered >= shipped:
            history[route].append((delivered - shipped).days)
            by_state[state].append((delivered - shipped).days)
    for table in (history, by_state):
        for values in table.values():
            values.sort()

    flagged, shipped_count, late_count, months = [], 0, 0, set()
    for bought, route, state, shipped, delivered, promised, score in orders:
        if not (start <= str(bought) <= END):
            continue
        past = history[route] if len(history[route]) >= 30 else by_state[state]
        shipped_count += 1
        months.add((bought.year, bought.month))
        late = delivered is not None and delivered > promised
        late_count += late
        slack = (promised - shipped).days  # transit days the parcel can take and still be on time
        for day in range(0, max(slack, 0) + 2):
            if delivered is not None and (delivered - shipped).days <= day:
                break  # arrived before ever being flagged
            still = len(past) - bisect_right(past, day)
            miss = len(past) - bisect_right(past, max(slack, day))
            # With no slower parcel on record, only flag once the date has already passed.
            risk = miss / still if still else float(day > slack)
            if day > slack or risk >= threshold:
                flagged.append((slack - day, late, delivered is not None, score))
                break
    return flagged, shipped_count, late_count, len(months)


def sample_size(p0, drop, alpha=0.05, power=0.8):
    """Orders per group for a two-sided two-proportion z-test."""
    p1 = p0 - drop
    mean = (p0 + p1) / 2
    z_a = NormalDist().inv_cdf(1 - alpha / 2)
    z_b = NormalDist().inv_cdf(power)
    top = z_a * sqrt(2 * mean * (1 - mean)) + z_b * sqrt(p0 * (1 - p0) + p1 * (1 - p1))
    return ceil((top / drop) ** 2)


def primary_design(start, threshold=0.5, drop=0.05):
    """Sizing when the primary analysis is the entered orders that miss their original promised date.

    "Missed" = delivered after it, or never delivered, so a cancellation cannot move an order out.
    """
    flagged, _, _, months = backtest(start, threshold)
    missed = [f for f in flagged if f[1] or not f[2]]
    other = [f for f in flagged if not (f[1] or not f[2])]

    def reviews(group):
        scores = [f[3] for f in group if f[3] is not None]
        return sum(s <= 2 for s in scores) / len(scores), len(scores) / len(group)

    baseline, reviewed = reviews(missed)
    other_baseline, other_reviewed = reviews(other)
    share = len(missed) / len(flagged)
    per_group = sample_size(baseline, drop)
    total = ceil(2 * per_group / (share * reviewed))
    return {
        "share": share, "baseline": baseline, "reviewed": reviewed,
        "other_baseline": other_baseline, "other_reviewed": other_reviewed,
        "per_group": per_group, "total": total, "months": total / (len(flagged) / months),
        "not_delivered": sum(not f[2] for f in flagged) / len(flagged),
    }


if __name__ == "__main__":
    for start in ("2018-01-01", "2018-05-01"):
        print(f"\n## Trigger backtest, orders bought {start} to {END}")
        print("threshold | flagged per month | % of shipped | % flagged that were late | "
              "% of late caught | median days of warning | % warned before the date | "
              "% reviewed | % 1-2 stars | % not delivered")
        for threshold in THRESHOLDS:
            flagged, shipped_count, late_count, months = backtest(start, threshold)
            n = len(flagged)
            warnings = sorted(f[0] for f in flagged)
            scores = [f[3] for f in flagged if f[3] is not None]
            bad = sum(s <= 2 for s in scores) / len(scores)
            print(f"{threshold} | {n / months:.0f} | {100 * n / shipped_count:.1f} | "
                  f"{100 * sum(f[1] for f in flagged) / n:.0f} | "
                  f"{100 * sum(f[1] for f in flagged) / late_count:.0f} | "
                  f"{warnings[n // 2]} | {100 * sum(w > 0 for w in warnings) / n:.0f} | "
                  f"{100 * len(scores) / n:.1f} | {100 * bad:.1f} | "
                  f"{100 * sum(not f[2] for f in flagged) / n:.1f}")

        print("\nthreshold | drop to detect, points | per group (reviewed) | total orders to enter | months")
        for threshold in THRESHOLDS:
            flagged, _, _, months = backtest(start, threshold)
            scores = [f[3] for f in flagged if f[3] is not None]
            p0 = sum(s <= 2 for s in scores) / len(scores)
            response = len(scores) / len(flagged)
            for drop in (0.03, 0.05, 0.10):
                n = sample_size(p0, drop)
                total = ceil(2 * n / response)
                print(f"{threshold} | {100 * drop:.0f} | {n} | {total} | {total / (len(flagged) / months):.1f}")

    # The chosen design: warning time for orders that did end up late, and guardrail sensitivity.
    for start in ("2018-01-01", "2018-05-01"):
        flagged, *_ = backtest(start, 0.5)
        late = sorted(f[0] for f in flagged if f[1])
        p = sum(not f[2] for f in flagged) / len(flagged)
        scores = [f[3] for f in flagged if f[3] is not None]
        p0 = sum(s <= 2 for s in scores) / len(scores)
        per_group = ceil(sample_size(p0, 0.05) * len(flagged) / len(scores))
        z = NormalDist().inv_cdf(0.975) + NormalDist().inv_cdf(0.8)
        print()
        print(f"from {start}, threshold 0.5: late orders warned before the date "
              f"{100 * sum(w > 0 for w in late) / len(late):.0f}%, median warning {late[len(late) // 2]} days; "
              f"{per_group} entered per group; detectable rise in non-delivery "
              f"{100 * z * sqrt(2 * p * (1 - p) / per_group):.1f} points")

    # Primary analysis: entered orders that miss their original promised date.
    z = NormalDist().inv_cdf(0.975) + NormalDist().inv_cdf(0.8)
    for start in ("2018-01-01", "2018-05-01"):
        print()
        print(f"## Primary analysis (missed orders only), from {start}")
        print("drop, points | missed share of entries % | baseline 1-2 stars % | reviewed % | "
              "reviewed missed orders per group | total orders to enter | months | "
              "detectable rise in non-delivery, points")
        for drop in (0.03, 0.05, 0.10):
            d = primary_design(start, drop=drop)
            p = d["not_delivered"]
            print(f"{100 * drop:.0f} | {100 * d['share']:.1f} | {100 * d['baseline']:.1f} | "
                  f"{100 * d['reviewed']:.1f} | {d['per_group']} | {d['total']} | {d['months']:.1f} | "
                  f"{100 * z * sqrt(2 * p * (1 - p) / (d['total'] / 2)):.1f}")

    # Sizing the other recommendations.
    late_by_handover = con.execute("""
        WITH i AS (SELECT order_id, min(shipping_limit_date) AS ship_by FROM order_items GROUP BY 1)
        SELECT o.order_delivered_carrier_date > i.ship_by AS missed, count(*),
               count(*) FILTER (o.order_delivered_customer_date::DATE
                                > o.order_estimated_delivery_date::DATE)
        FROM orders o JOIN i USING (order_id)
        WHERE o.order_status = 'delivered' AND o.order_delivered_customer_date IS NOT NULL
          AND o.order_delivered_carrier_date IS NOT NULL
        GROUP BY 1 ORDER BY 1""").fetchall()
    (_, ok_n, ok_late), (_, missed_n, missed_late) = late_by_handover
    print(f"\nlate orders above the on-time-handover rate, among missed handovers: "
          f"{missed_late - missed_n * ok_late / ok_n:.0f} of {ok_late + missed_late} late orders")
