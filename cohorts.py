"""Phase 4: monthly first-order cohorts and repeat purchase."""
from math import sqrt

import duckdb

con = duckdb.connect("olist.duckdb", read_only=True)

# Order volume collapses after August 2018, so follow-up stops here.
END = "DATE '2018-08-31'"


def show(title, sql):
    cur = con.execute(sql)
    print(f"\n## {title}")
    print(*[c[0] for c in cur.description], sep=" | ")
    for row in cur.fetchall():
        print(*row, sep=" | ")


con.execute("""
CREATE TEMP VIEW o AS
SELECT c.customer_unique_id AS cust, o.order_id, o.order_purchase_timestamp AS ts,
       o.order_purchase_timestamp::DATE AS day, o.order_status AS status,
       o.order_delivered_customer_date AS delivered,
       o.order_estimated_delivery_date::DATE AS promised
FROM orders o JOIN customers c USING (customer_id)
""")
con.execute("""
CREATE TEMP VIEW f AS  -- each customer's first order
SELECT * FROM o QUALIFY row_number() OVER (PARTITION BY cust ORDER BY ts, order_id) = 1
""")

show("Orders per month (tail of the data)", """
    SELECT strftime(ts, '%Y-%m') AS month, count(*) AS orders FROM o
    WHERE ts >= '2018-06-01' GROUP BY 1 ORDER BY 1""")

show("What a repeat is", """
    WITH c AS (SELECT cust, count(*) AS n, count(DISTINCT day) AS days FROM o GROUP BY 1)
    SELECT count(*) AS customers,
           count(*) FILTER (n > 1) AS two_plus_orders,
           count(*) FILTER (days > 1) AS ordered_on_two_plus_days,
           round(100 * avg((n > 1)::INT), 2) AS pct_any,
           round(100 * avg((days > 1)::INT), 2) AS pct_later_day
    FROM c""")

# A repeat from here on = an order on a later calendar day than the first.
con.execute("""
CREATE TEMP VIEW gap AS
SELECT f.cust, f.day AS first_day,
       min(date_diff('day', f.day, o.day)) FILTER (o.day > f.day) AS days_to_repeat
FROM f JOIN o USING (cust) GROUP BY 1, 2
""")

for window in (90, 180):
    show(f"Repeat within {window} days (customers with a full window)", f"""
        SELECT count(*) AS customers,
               round(100 * avg(coalesce(days_to_repeat <= {window}, false)::INT), 2) AS pct_repeat
        FROM gap WHERE first_day >= '2017-01-01' AND first_day + {window} <= {END}""")

months = ", ".join(
    f"""CASE WHEN cohort + INTERVAL {k} MONTH <= {END} - INTERVAL 30 DAY THEN
        round(100.0 * count(DISTINCT cust) FILTER (k = {k}) / count(DISTINCT cust), 2) END AS m{k}"""
    for k in range(1, 7)
)
show("Cohorts: % ordering again in month k after the first-order month", f"""
    WITH x AS (
        SELECT f.cust, date_trunc('month', f.day)::DATE AS cohort,
               CASE WHEN o.day > f.day THEN date_diff('month', f.day, o.day) END AS k
        FROM f JOIN o USING (cust)
        WHERE f.day >= '2017-01-01' AND f.day <= {END})
    SELECT strftime(cohort, '%Y-%m') AS cohort, count(DISTINCT cust) AS customers, {months}
    FROM x GROUP BY x.cohort ORDER BY x.cohort""")

# Good vs not-good first order. The clock starts once the customer has both received the parcel
# and answered the review, so a repeat cannot come before the experience it is compared against.
con.execute("""
CREATE TEMP VIEW g AS
WITH r AS (
    SELECT order_id, review_score, review_answer_timestamp FROM order_reviews
    QUALIFY row_number() OVER (
        PARTITION BY order_id ORDER BY review_answer_timestamp DESC, review_id) = 1
)
SELECT f.cust,
       CASE WHEN f.delivered::DATE > f.promised THEN 'late'
            WHEN r.review_score >= 4 THEN 'good'
            ELSE 'on time, 1-3 stars' END AS first_order,
       greatest(f.delivered, r.review_answer_timestamp)::DATE AS start
FROM f JOIN r USING (order_id)
WHERE f.status = 'delivered' AND f.delivered IS NOT NULL AND f.day >= '2017-01-01'
""")

for window in (90, 180):
    rows = con.execute(f"""
        WITH x AS (
            SELECT g.cust, g.first_order,
                   count(o.order_id) FILTER (o.day > g.start AND o.day <= g.start + {window}) > 0
                       AS repeated
            FROM g JOIN o USING (cust)
            WHERE g.start + {window} <= {END}
            GROUP BY 1, 2)
        SELECT first_order, count(*), count(*) FILTER (repeated) FROM x GROUP BY 1""").fetchall()
    n = {name: (total, rep) for name, total, rep in rows}
    n["not good (both)"] = tuple(map(sum, zip(n["late"], n["on time, 1-3 stars"])))
    print(f"\n## Repeat within {window} days of the first order's outcome")
    print("first_order | customers | repeaters | pct | good minus this, points (95% CI)")
    gn, gr = n["good"]
    for name in ("good", "not good (both)", "on time, 1-3 stars", "late"):
        total, rep = n[name]
        p, pg = rep / total, gr / gn
        line = f"{name} | {total} | {rep} | {100 * p:.2f}"
        if name != "good":
            half = 1.96 * sqrt(p * (1 - p) / total + pg * (1 - pg) / gn)
            line += f" | {100 * (pg - p):+.2f} ({100 * (pg - p - half):+.2f} to {100 * (pg - p + half):+.2f})"
        print(line)
