"""Draw the comments to label: 1-2 star reviews on on-time orders, multi-item vs one item.

The two groups are shuffled together and printed without their group when labelling.
Run with --summary to count the labels saved in docs/comment_labels.csv (labelled by an AI model).
"""
import csv
import random
import sys
from collections import Counter
from math import sqrt

import duckdb

SIZES = {"multi": 150, "single": 100}

con = duckdb.connect("olist.duckdb", read_only=True)

pool = con.execute("""
WITH r AS (
    SELECT order_id, review_id, review_score, review_comment_message FROM order_reviews
    QUALIFY row_number() OVER (
        PARTITION BY order_id ORDER BY review_answer_timestamp DESC, review_id) = 1
),
i AS (SELECT order_id, count(*) AS items FROM order_items GROUP BY 1)
SELECT o.order_id, CASE WHEN i.items > 1 THEN 'multi' ELSE 'single' END AS grp,
       regexp_replace(r.review_comment_message, '\\s+', ' ', 'g') AS comment
FROM orders o JOIN r USING (order_id) JOIN i USING (order_id)
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date::DATE <= o.order_estimated_delivery_date::DATE
  AND r.review_score <= 2 AND trim(coalesce(r.review_comment_message, '')) <> ''
ORDER BY o.order_id
""").fetchall()


def summary():
    """Share of each complaint type per group, with 95% Wilson intervals."""
    with open("docs/comment_labels.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    counts = Counter((row["group"], row["label"]) for row in rows)
    print("label | group | count | pct (95% CI)")
    for label, _ in Counter(row["label"] for row in rows).most_common():
        for grp, n in SIZES.items():
            k = counts[grp, label]
            p, z = k / n, 1.96
            mid = (p + z * z / (2 * n)) / (1 + z * z / n)
            half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
            print(f"{label} | {grp} | {k} | {100 * p:.0f} ({100 * (mid - half):.0f} to {100 * (mid + half):.0f})")


def by_sellers():
    """Missing/partial share of the multi-item sample, by number of sellers on the order."""
    sellers = dict(con.execute(
        "SELECT order_id, count(DISTINCT seller_id) FROM order_items GROUP BY 1").fetchall())
    with open("docs/comment_labels.csv", encoding="utf-8") as f:
        multi = [row for row in csv.DictReader(f) if row["group"] == "multi"]
    print()
    print("multi-item sample | comments | missing/partial pct")
    for name, test in (("one seller", lambda n: n == 1), ("several sellers", lambda n: n > 1)):
        group = [row for row in multi if test(sellers[row["order_id"]])]
        k = sum(row["label"] == "missing/partial" for row in group)
        print(f"{name} | {len(group)} | {100 * k / len(group):.0f}")


def sample():
    rng = random.Random(42)
    picked = []
    for grp, size in SIZES.items():
        picked += rng.sample([row for row in pool if row[1] == grp], size)
    rng.shuffle(picked)
    return picked


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for grp in SIZES:
        print(f"# pool {grp}: {sum(row[1] == grp for row in pool)}", file=sys.stderr)
    if "--summary" in sys.argv:
        summary()
        by_sellers()
        sys.exit()
    for number, (_, _, comment) in enumerate(sample(), 1):
        print(f"{number}\t{comment}")
