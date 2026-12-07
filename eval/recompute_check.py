"""Recompute gold answers 21 and 23 from the raw CSVs, without DuckDB or the reference SQL.

A second method for two of the answers in questions.json, written by the same AI model.
Exits with an error if either figure differs from the expected value.

Usage: .venv\\Scripts\\python eval\\recompute_check.py
"""
import csv
from datetime import date, timedelta
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"


def rows(name):
    with open(DATA / f"{name}.csv", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def day(text):
    return date.fromisoformat(text[:10])


def review_scores(orders):
    """Q21: average score of each order's latest review, (late, on time), delivered orders."""
    latest = {}
    for r in sorted(rows("olist_order_reviews_dataset"),
                    key=lambda r: r["review_answer_timestamp"]):
        latest[r["order_id"]] = int(r["review_score"])
    scores = {True: [], False: []}
    for o in orders:
        if (o["order_status"] == "delivered" and o["order_delivered_customer_date"]
                and o["order_id"] in latest):
            late = day(o["order_delivered_customer_date"]) > day(o["order_estimated_delivery_date"])
            scores[late].append(latest[o["order_id"]])
    return tuple(round(sum(scores[late]) / len(scores[late]), 2) for late in (True, False))


def repeat_rate(orders):
    """Q23: percentage of people who order again on a later day within 180 days."""
    person = {r["customer_id"]: r["customer_unique_id"] for r in rows("olist_customers_dataset")}
    days = {}
    for o in orders:
        days.setdefault(person[o["customer_id"]], []).append(day(o["order_purchase_timestamp"]))
    eligible = repeated = 0
    for dates in days.values():
        first = min(dates)
        if first >= date(2017, 1, 1) and first + timedelta(180) <= date(2018, 8, 31):
            eligible += 1
            repeated += any(first < d <= first + timedelta(180) for d in dates)
    return round(100 * repeated / eligible, 2)


def main():
    orders = rows("olist_orders_dataset")
    checks = (
        ("Q21 average stars (late, on time)", review_scores(orders), (2.27, 4.29)),
        ("Q23 repeat rate within 180 days, %", repeat_rate(orders), 2.01),
    )
    for name, got, expected in checks:
        print(f"{name}: {got}, expected {expected}, {'match' if got == expected else 'MISMATCH'}")
    if any(got != expected for _, got, expected in checks):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
