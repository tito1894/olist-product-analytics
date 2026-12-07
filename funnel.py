"""Phase 3: order-lifecycle funnel (purchased > approved > shipped > delivered > reviewed)."""
import duckdb

con = duckdb.connect("olist.duckdb", read_only=True)


def show(title, sql):
    cur = con.execute(sql)
    print(f"\n## {title}")
    print(*[c[0] for c in cur.description], sep=" | ")
    for row in cur.fetchall():
        print(*row, sep=" | ")


# One row per order. "shipped" = handed to the carrier. Temp views leave the database unchanged.
con.execute("""
CREATE TEMP VIEW o AS
WITH r AS (
    SELECT order_id, review_score, review_creation_date FROM order_reviews
    QUALIFY row_number() OVER (
        PARTITION BY order_id ORDER BY review_answer_timestamp DESC, review_id) = 1
),
i AS (  -- first item's seller, earliest handover deadline
    SELECT order_id, arg_min(seller_id, order_item_id) AS seller_id,
           min(shipping_limit_date) AS ship_by
    FROM order_items GROUP BY 1
)
SELECT o.order_id, o.order_status AS status,
       o.order_purchase_timestamp AS bought, o.order_approved_at AS approved,
       o.order_delivered_carrier_date AS shipped, o.order_delivered_customer_date AS delivered,
       o.order_estimated_delivery_date::DATE AS promised, i.ship_by,
       r.review_score AS score, r.review_creation_date::DATE AS survey_date,
       c.customer_state AS to_state, s.seller_state AS from_state
FROM orders o
JOIN customers c USING (customer_id)
LEFT JOIN i USING (order_id)
LEFT JOIN sellers s USING (seller_id)
LEFT JOIN r USING (order_id)
""")

# Delivered orders with all timestamps present and in order.
con.execute("""
CREATE TEMP VIEW t AS
SELECT *, delivered::DATE > promised AS late,
       date_diff('second', bought, approved) / 86400.0 AS d_approval,
       date_diff('second', approved, shipped) / 86400.0 AS d_handling,
       date_diff('second', shipped, delivered) / 86400.0 AS d_transit
FROM o
WHERE status = 'delivered' AND bought <= approved AND approved <= shipped AND shipped <= delivered
""")

show("Orders reaching each step", """
    SELECT count(*) AS purchased, count(approved) AS approved, count(shipped) AS shipped,
           count(*) FILTER (status = 'delivered' AND delivered IS NOT NULL) AS delivered,
           count(score) FILTER (status = 'delivered' AND delivered IS NOT NULL) AS delivered_reviewed
    FROM o""")

show("Where undelivered orders stopped", """
    SELECT status, count(*) AS orders, count(approved) AS approved, count(shipped) AS shipped,
           count(score) AS reviewed, round(avg(score), 2) AS avg_score
    FROM o WHERE status <> 'delivered' GROUP BY 1 ORDER BY 2 DESC""")

show("Timestamp quality (delivered orders)", """
    SELECT count(*) AS delivered,
           count(*) - (SELECT count(*) FROM t) AS excluded_from_timing,
           count(*) FILTER (shipped < approved) AS shipped_before_approved,
           count(*) FILTER (delivered < shipped) AS delivered_before_shipped
    FROM o WHERE status = 'delivered'""")

for stage in ("d_approval", "d_handling", "d_transit"):
    show(f"Days in {stage[2:]}", f"""
        SELECT late, count(*) AS orders, round(avg({stage}), 1) AS mean,
               round(median({stage}), 1) AS median,
               round(quantile_cont({stage}, 0.9), 1) AS p90
        FROM t GROUP BY 1 ORDER BY 1""")

show("Late rate by whether the seller met the handover deadline", """
    SELECT shipped > ship_by AS seller_missed_deadline, count(*) AS orders,
           round(100 * avg(late::INT), 1) AS pct_late,
           count(*) FILTER (late) AS late_orders
    FROM t GROUP BY 1 ORDER BY 1""")

# What-if: cap one stage at its typical (median) time and recount. Transit is typical for the route.
show("Late orders that would have been on time if one stage had been typical", """
    WITH m AS (SELECT median(d_approval) AS a, median(d_handling) AS h FROM t),
    route AS (SELECT from_state, to_state, median(d_transit) AS tr FROM t GROUP BY 1, 2),
    x AS (
        SELECT t.delivered, t.promised,
               greatest(d_approval - m.a, 0) AS xa,
               greatest(d_handling - m.h, 0) AS xh,
               greatest(d_transit - route.tr, 0) AS xt
        FROM t CROSS JOIN m JOIN route USING (from_state, to_state)
        WHERE late
    )
    SELECT count(*) AS late_orders,
           round(100 * avg(((delivered - to_microseconds((xa * 86400e6)::BIGINT))::DATE
                            <= promised)::INT), 1) AS pct_fixed_by_approval,
           round(100 * avg(((delivered - to_microseconds((xh * 86400e6)::BIGINT))::DATE
                            <= promised)::INT), 1) AS pct_fixed_by_handling,
           round(100 * avg(((delivered - to_microseconds((xt * 86400e6)::BIGINT))::DATE
                            <= promised)::INT), 1) AS pct_fixed_by_transit
    FROM x""")

show("By customer region", """
    SELECT CASE
             WHEN to_state IN ('AC','AM','AP','PA','RO','RR','TO') THEN 'North'
             WHEN to_state IN ('AL','BA','CE','MA','PB','PE','PI','RN','SE') THEN 'Northeast'
             WHEN to_state IN ('DF','GO','MT','MS') THEN 'Center-West'
             WHEN to_state IN ('ES','MG','RJ','SP') THEN 'Southeast'
             ELSE 'South' END AS region,
           count(*) AS orders,
           round(median(d_transit), 1) AS median_transit,
           round(avg(date_diff('day', bought::DATE, promised)), 1) AS avg_promised_days,
           round(100 * avg(late::INT), 1) AS pct_late,
           count(*) FILTER (late) AS late_orders
    FROM t GROUP BY 1 ORDER BY pct_late DESC""")

show("Share of sellers' orders shipped from SP", """
    SELECT round(100 * avg((from_state = 'SP')::INT), 1) AS pct_orders_from_sp FROM t""")

show("Review survey dated before delivery", """
    SELECT late, count(*) AS reviewed,
           round(100 * avg((survey_date < delivered::DATE)::INT), 1) AS pct_survey_before_delivery
    FROM t WHERE score IS NOT NULL GROUP BY 1 ORDER BY 1""")

con.execute("""
CREATE TEMP VIEW d AS
SELECT bought, from_state, to_state, score, survey_date < delivered::DATE AS surveyed_early,
       date_diff('day', bought::DATE, delivered::DATE) AS days,
       date_diff('day', bought::DATE, promised) AS promised_days,
       date_diff('day', promised, delivered::DATE) AS days_late
FROM o WHERE status = 'delivered' AND delivered IS NOT NULL
""")

# Backtest: learn each route's 90th percentile on the previous 12 months, apply it to later orders.
# Routes with under 30 orders fall back to the customer state's 90th percentile.
for split in ("2018-01-01", "2018-05-01"):
    show(f"Route p90 promise, learned before {split}, tested after", f"""
        WITH past AS (
            SELECT * FROM d
            WHERE bought < DATE '{split}' AND bought >= DATE '{split}' - INTERVAL 12 MONTH),
        route AS (SELECT from_state, to_state, quantile_cont(days, 0.9) AS p FROM past
                  GROUP BY 1, 2 HAVING count(*) >= 30),
        state AS (SELECT to_state, quantile_cont(days, 0.9) AS p FROM past GROUP BY 1),
        x AS (
            SELECT d.*, ceil(coalesce(route.p, state.p)) AS p90_days
            FROM d LEFT JOIN route USING (from_state, to_state) LEFT JOIN state USING (to_state)
            WHERE d.bought >= DATE '{split}')
        SELECT CASE WHEN to_state IN ('AL','BA','CE','MA','PB','PE','PI','RN','SE')
                    THEN 'Northeast' ELSE 'Other regions' END AS customers,
               count(*) AS orders,
               round(avg(promised_days), 1) AS current_days,
               round(avg(p90_days), 1) AS p90_days,
               round(100 * avg((days > promised_days)::INT), 1) AS current_pct_late,
               round(100 * avg((days > p90_days)::INT), 1) AS p90_pct_late
        FROM x WHERE p90_days IS NOT NULL GROUP BY ROLLUP (1) ORDER BY 1""")

show("Late orders: score by delay length and survey timing", """
    SELECT CASE WHEN days_late <= 3 THEN '01-03' WHEN days_late <= 7 THEN '04-07'
                WHEN days_late <= 14 THEN '08-14' ELSE '15+' END AS days_late,
           surveyed_early, count(*) AS orders, round(avg(score), 2) AS avg_score,
           round(100 * avg((score <= 2)::INT), 1) AS pct_1_2_star
    FROM d WHERE days_late > 0 AND score IS NOT NULL GROUP BY 1, 2 ORDER BY 1, 2""")
