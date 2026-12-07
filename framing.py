"""Phase 1 baselines: north star, guardrails and headline numbers."""
import duckdb

con = duckdb.connect("olist.duckdb", read_only=True)


def show(title, sql):
    cur = con.execute(sql)
    print(f"\n## {title}")
    print(*[c[0] for c in cur.description], sep=" | ")
    for row in cur.fetchall():
        print(*row, sep=" | ")


# One review per order (latest answered). Late = delivered after the promised day.
BASE = """
WITH r AS (
    SELECT order_id, review_score FROM order_reviews
    QUALIFY row_number() OVER (
        PARTITION BY order_id ORDER BY review_answer_timestamp DESC, review_id) = 1
),
d AS (
    SELECT r.review_score AS score,
           o.order_delivered_customer_date::DATE > o.order_estimated_delivery_date::DATE AS late
    FROM orders o LEFT JOIN r USING (order_id)
    WHERE o.order_status = 'delivered' AND o.order_delivered_customer_date IS NOT NULL
)
"""

show("North star: good order rate (delivered and reviewed orders)", BASE + """
    SELECT count(*) AS reviewed_orders,
           round(100 * avg((NOT late AND score >= 4)::INT), 1) AS pct_good,
           round(100 * avg((NOT late AND score <= 3)::INT), 1) AS pct_on_time_1_to_3_stars,
           round(100 * avg(late::INT), 1) AS pct_late
    FROM d WHERE score IS NOT NULL""")

show("Gaming ceiling: every late order relabelled on time, scores unchanged", BASE + """
    SELECT round(100 * avg((NOT late)::INT), 1) AS on_time_now,
           100.0 AS on_time_padded,
           round(100 * avg((NOT late AND score >= 4)::INT), 1) AS good_now,
           round(100 * avg((score >= 4)::INT), 1) AS good_padded
    FROM d WHERE score IS NOT NULL""")

show("Review coverage of delivered orders", BASE + """
    SELECT count(*) AS delivered, round(100.0 * count(score) / count(*), 1) AS pct_reviewed
    FROM d""")

show("Lateness and review score", BASE + """
    SELECT late, count(*) AS orders, round(avg(score), 2) AS avg_score,
           round(100 * avg((score <= 2)::INT), 1) AS pct_1_2_star
    FROM d GROUP BY late ORDER BY late""")

# Repeat = ordered again on a later day within 180 days. Only customers whose first order (from 2017)
# leaves a full 180 days before 31 August 2018, where order volume stops.
show("Repeat rate", """
    WITH o AS (
        SELECT customer_unique_id AS cust, order_purchase_timestamp::DATE AS day
        FROM orders JOIN customers USING (customer_id)),
    c AS (SELECT cust, min(day) AS first_day, count(*) AS n FROM o GROUP BY 1),
    x AS (
        SELECT c.cust, c.first_day, c.n,
               count(*) FILTER (o.day > c.first_day AND o.day <= c.first_day + 180) > 0 AS repeated
        FROM c JOIN o USING (cust) GROUP BY ALL)
    SELECT count(*) FILTER (first_day >= DATE '2017-01-01' AND first_day + 180 <= DATE '2018-08-31')
               AS customers,
           round(100 * avg(repeated::INT) FILTER (
               first_day >= DATE '2017-01-01' AND first_day + 180 <= DATE '2018-08-31'), 1)
               AS pct_repeat_180d,
           round(100 * avg((n > 1)::INT), 1) AS pct_two_plus_orders_any_time
    FROM x""")

show("Guardrail 1: promised delivery time in days (all orders)", """
    SELECT round(avg(date_diff('day', order_purchase_timestamp, order_estimated_delivery_date)), 1)
               AS avg_days,
           median(date_diff('day', order_purchase_timestamp, order_estimated_delivery_date))
               AS median_days
    FROM orders""")

# Only orders whose promised date is before the last delivery in the data, so each had time to arrive.
show("Guardrail 2: non-delivery rate (orders past their promised date)", """
    SELECT count(*) AS orders,
           round(100 * avg((order_status <> 'delivered')::INT), 2) AS pct_not_delivered,
           round(100 * avg((order_status IN ('canceled', 'unavailable'))::INT), 2)
               AS pct_canceled_or_unavailable
    FROM orders
    WHERE order_estimated_delivery_date::DATE
          < (SELECT max(order_delivered_customer_date)::DATE FROM orders)""")
