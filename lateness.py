"""Phase 5: is lateness still associated with bad reviews among comparable orders?

Stratification: compare late with on-time orders inside cells that share the same controls, then
average the gaps weighted by the number of late orders. Confidence intervals come from a bootstrap.
"""
import random
from collections import defaultdict

import duckdb

con = duckdb.connect("olist.duckdb", read_only=True)

rows = con.execute("""
WITH r AS (
    SELECT order_id, review_score FROM order_reviews
    QUALIFY row_number() OVER (
        PARTITION BY order_id ORDER BY review_answer_timestamp DESC, review_id) = 1
),
i AS (  -- category of the first item, total item price
    SELECT order_id, arg_min(product_id, order_item_id) AS product_id, sum(price) AS price
    FROM order_items GROUP BY 1
)
SELECT coalesce(p.product_category_name, 'unknown') AS category,
       c.customer_state AS state,
       ntile(4) OVER (ORDER BY i.price, o.order_id) AS price_band,
       strftime(o.order_purchase_timestamp, '%Y-%m') AS month,
       date_diff('day', o.order_estimated_delivery_date::DATE,
                 o.order_delivered_customer_date::DATE) AS days_late,
       r.review_score AS score
FROM orders o
JOIN r USING (order_id)
JOIN i USING (order_id)
JOIN customers c USING (customer_id)
JOIN products p USING (product_id)
WHERE o.order_status = 'delivered' AND o.order_delivered_customer_date IS NOT NULL
ORDER BY o.order_id
""").fetchall()

CONTROLS = {
    "no controls": lambda r: (),
    "category, state, price": lambda r: (r[0], r[1], r[2]),
    "category, state, price, month": lambda r: (r[0], r[1], r[2], r[3]),
}
BANDS = {"any delay": (1, 10**6), "1-3 days": (1, 3), "4-7 days": (4, 7), "8+ days": (8, 10**6)}


def gaps(sample, key, lo, hi):
    """Late-minus-on-time gap in (share of 1-2 stars, mean stars), and late orders matched."""
    cells = defaultdict(lambda: [0, 0, 0, 0, 0, 0])  # late: n, bad, stars; on time: n, bad, stars
    for r in sample:
        days_late, score = r[4], r[5]
        if days_late <= 0:
            at = 3
        elif lo <= days_late <= hi:
            at = 0
        else:
            continue
        cell = cells[key(r)]
        cell[at] += 1
        cell[at + 1] += score <= 2
        cell[at + 2] += score
    matched = bad = stars = 0
    for n1, b1, s1, n0, b0, s0 in cells.values():
        if n1 and n0:
            matched += n1
            bad += b1 - n1 * b0 / n0
            stars += s1 - n1 * s0 / n0
    return 100 * bad / matched, stars / matched, matched


def interval(values):
    values = sorted(values)
    return values[int(0.025 * len(values))], values[int(0.975 * len(values)) - 1]


random.seed(42)
samples = [random.choices(rows, k=len(rows)) for _ in range(200)]
total_late = sum(r[4] > 0 for r in rows)
print(f"orders: {len(rows)}, late: {total_late}")

print("\ncontrols | delay | late orders matched | extra 1-2 star share, points (95% CI) | "
      "star gap (95% CI)")
runs = [(c, "any delay") for c in CONTROLS]
runs += [("category, state, price", b) for b in BANDS if b != "any delay"]
for control, band in runs:
    key, (lo, hi) = CONTROLS[control], BANDS[band]
    bad, stars, matched = gaps(rows, key, lo, hi)
    boot = [gaps(s, key, lo, hi) for s in samples]
    bad_lo, bad_hi = interval([b[0] for b in boot])
    st_lo, st_hi = interval([b[1] for b in boot])
    print(f"{control} | {band} | {matched} | {bad:+.1f} ({bad_lo:+.1f} to {bad_hi:+.1f}) | "
          f"{stars:+.2f} ({st_lo:+.2f} to {st_hi:+.2f})")

# How the 1-2 star reviews split, and how many go with lateness beyond the on-time rate.
bad = [r for r in rows if r[5] <= 2]
gap = gaps(rows, CONTROLS["category, state, price"], *BANDS["any delay"])[0]
excess = gap * total_late / len(rows)
share_bad = 100 * len(bad) / len(rows)
print(f"\n1-2 star share: {share_bad:.1f}%")
print(f"1-2 star reviews from late orders: {100 * sum(r[4] > 0 for r in bad) / len(bad):.1f}%")
print(f"if late orders reviewed like comparable on-time ones: -{excess:.1f} points, "
      f"to {share_bad - excess:.1f}% ({100 * excess / share_bad:.0f}% of 1-2 star reviews)")
