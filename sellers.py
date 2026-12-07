"""Phase 6: do lateness and bad reviews concentrate in particular sellers or categories?"""
import duckdb

con = duckdb.connect("olist.duckdb", read_only=True)


def show(title, sql):
    cur = con.execute(sql)
    print(f"\n## {title}")
    print(*[c[0] for c in cur.description], sep=" | ")
    for row in cur.fetchall():
        print(*row, sep=" | ")


# Delivered, reviewed orders. Seller and category come from the first item.
con.execute("""
CREATE TEMP VIEW d AS
WITH r AS (
    SELECT order_id, review_score, review_comment_message FROM order_reviews
    QUALIFY row_number() OVER (
        PARTITION BY order_id ORDER BY review_answer_timestamp DESC, review_id) = 1
),
i AS (
    SELECT order_id, arg_min(seller_id, order_item_id) AS seller_id,
           arg_min(product_id, order_item_id) AS product_id,
           count(*) AS items, count(DISTINCT seller_id) AS n_sellers,
           min(shipping_limit_date) AS ship_by
    FROM order_items GROUP BY 1
)
SELECT o.order_id, i.seller_id, i.items, i.n_sellers,
       coalesce(t.product_category_name_english, p.product_category_name, 'unknown') AS category,
       year(o.order_purchase_timestamp) AS yr,
       s.seller_state AS from_state, c.customer_state AS to_state,
       (o.order_delivered_customer_date::DATE > o.order_estimated_delivery_date::DATE)::INT AS late,
       (r.review_score <= 2)::INT AS bad,
       (o.order_delivered_carrier_date > i.ship_by)::INT AS missed_handover,
       r.review_comment_message IS NOT NULL AS has_comment
FROM orders o
JOIN r USING (order_id)
JOIN i USING (order_id)
JOIN customers c USING (customer_id)
JOIN sellers s USING (seller_id)
JOIN products p USING (product_id)
LEFT JOIN product_category_name_translation t USING (product_category_name)
WHERE o.order_status = 'delivered' AND o.order_delivered_customer_date IS NOT NULL
""")

# Seller measures use single-seller orders, so a problem is not pinned on the wrong seller.
con.execute("""
CREATE TEMP VIEW s AS
WITH route AS (SELECT from_state, to_state, avg(late) AS expected FROM d GROUP BY 1, 2)
SELECT seller_id, count(*) AS orders, sum(late) AS late, sum(bad) AS bad,
       sum(expected) AS expected_late
FROM d JOIN route USING (from_state, to_state)
WHERE n_sellers = 1 GROUP BY 1
""")

show("Seller sizes", """
    SELECT count(*) AS sellers, count(*) FILTER (orders >= 30) AS with_30_plus,
           round(100.0 * sum(orders) FILTER (orders >= 30) / sum(orders), 1) AS pct_orders_30_plus
    FROM s""")

show("Concentration: largest sellers by volume vs share of problems", """
    WITH x AS (SELECT *, percent_rank() OVER (ORDER BY orders DESC, seller_id) AS pr FROM s)
    SELECT 'top 10% by orders' AS sellers,
           round(100.0 * sum(orders) FILTER (pr < 0.1) / sum(orders), 1) AS pct_orders,
           round(100.0 * sum(late) FILTER (pr < 0.1) / sum(late), 1) AS pct_late,
           round(100.0 * sum(bad) FILTER (pr < 0.1) / sum(bad), 1) AS pct_bad
    FROM x""")

# Flag a seller when even the low end of the 95% interval (Wilson) is above the overall rate.
for measure in ("late", "bad"):
    show(f"Sellers (30+ orders) clearly above the overall {measure} rate", f"""
        WITH base AS (SELECT sum({measure}) / sum(orders) AS p0 FROM s),
        x AS (
            SELECT s.*, base.p0, {measure} / orders AS p FROM s CROSS JOIN base WHERE orders >= 30),
        f AS (
            SELECT *, (p + 1.92 / orders - 1.96 * sqrt(p * (1 - p) / orders + 0.9604 / orders ** 2))
                      / (1 + 3.8416 / orders) > p0 AS flag
            FROM x)
        SELECT count(*) FILTER (flag) AS flagged_sellers,
               round(100.0 * sum(orders) FILTER (flag) / (SELECT sum(orders) FROM s), 1) AS pct_orders,
               round(100.0 * sum({measure}) FILTER (flag) / (SELECT sum({measure}) FROM s), 1)
                   AS pct_of_all_{measure},
               round(sum({measure} - p0 * orders) FILTER (flag)) AS excess_over_average,
               round(100.0 * sum({measure} - p0 * orders) FILTER (flag)
                     / (SELECT sum({measure}) FROM s), 1) AS excess_pct_of_all
        FROM f""")

show("Late-flag sellers: is it their routes? (flag = 30+ orders, late rate 1.5x the average)", """
    SELECT count(*) AS sellers, sum(orders) AS orders, sum(late) AS late_orders,
           round(sum(expected_late)) AS expected_from_routes
    FROM s WHERE orders >= 30 AND late / orders > 1.5 * (SELECT sum(late) / sum(orders) FROM s)""")

# Persistence: do the worst 10% of sellers in 2017 stay worse in 2018?
for name, value, where in (
    ("late rate", "late", "true"),
    ("missed handover deadline", "missed_handover", "true"),
    ("1-2 star rate on on-time orders", "bad", "late = 0"),
):
    show(f"Persistence of {name} (20+ orders in each year)", f"""
        WITH y AS (
            SELECT seller_id, yr, avg({value}) AS p, sum({value}) AS k, count(*) AS n
            FROM d WHERE n_sellers = 1 AND yr IN (2017, 2018) AND {where}
            GROUP BY 1, 2 HAVING count(*) >= 20),
        j AS (
            SELECT a.seller_id, b.k, b.n,
                   percent_rank() OVER (ORDER BY a.p DESC, a.seller_id) < 0.1 AS worst
            FROM y a JOIN y b ON a.seller_id = b.seller_id AND a.yr = 2017 AND b.yr = 2018)
        SELECT CASE WHEN worst THEN 'worst 10% in 2017' ELSE 'others' END AS sellers,
               count(*) AS n_sellers, round(100.0 * sum(k) / sum(n), 1) AS pct_in_2018
        FROM j GROUP BY 1 ORDER BY 1 DESC""")

show("Categories with 1,000+ orders, by 1-2 star share", """
    SELECT category, count(*) AS orders,
           round(100.0 * count(*) / (SELECT count(*) FROM d), 1) AS pct_orders,
           round(100 * avg(late), 1) AS pct_late,
           round(100 * avg(bad), 1) AS pct_bad,
           round(100 * avg(bad) FILTER (late = 0), 1) AS pct_bad_when_on_time
    FROM d GROUP BY 1 HAVING count(*) >= 1000 ORDER BY pct_bad DESC""")

show("On-time orders: bad reviews by order shape", """
    SELECT CASE WHEN n_sellers > 1 THEN '3: several sellers'
                WHEN items > 1 THEN '2: several items, one seller'
                ELSE '1: one item' END AS shape,
           count(*) AS orders, round(100 * avg(bad), 1) AS pct_bad,
           sum(bad) AS bad_reviews,
           round(100.0 * sum(bad) / sum(sum(bad)) OVER (), 1) AS pct_of_on_time_bad,
           round(100 * avg(has_comment::INT) FILTER (bad = 1), 1) AS pct_bad_with_comment
    FROM d WHERE late = 0 GROUP BY 1 ORDER BY 1""")
