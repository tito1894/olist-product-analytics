# Retention: do customers come back?

## Very few do
Customers are grouped by the month of their first order. For cohorts from January 2017, no later month brought back more than **0.72%** of a cohort, and there is no clear sign that newer cohorts retain better.

**Repeat rate: 2.0% order again on a later day within 180 days.**

| Definition | Rate |
|---|---|
| Two or more orders, any time | 3.12% |
| Ordered again on a later day, any time | 2.24% |
| Ordered again on a later day, within 90 days | 1.33% |
| **Ordered again on a later day, within 180 days** | **2.01%** |

The simple 3.1% count includes 848 customers whose orders were all placed on one day, possibly one shopping trip split into several orders. It also gives early customers more time to return than late ones. The chosen definition removes both problems.

## Does a good first order bring people back?
The clock starts once the first parcel has arrived and the review is answered.

| First order | Repeat within 90 days | Repeat within 180 days |
|---|---|---|
| Good (on time, 4–5 stars) | 1.10% | 1.80% |
| Not good | 0.87% | 1.57% |
| Of which: late | 0.75% | 1.35% |
| Gap, good minus not good, in points (95% CI) | +0.23 (+0.07 to +0.39) | +0.23 (−0.03 to +0.50) |

Good first orders go with slightly higher repeat. The gap is statistically significant at 90 days only, and it is an association, not proof of cause.

**Delivery does not fix retention.** Even customers with a good first order repeated at only 1.80% within 180 days, so making every order good would leave repeat at about the same level.

One possible reason, which this data cannot test: customers buy through marketplaces and may not know Olist exists.

Reproduce the numbers with `.venv\Scripts\python cohorts.py`.
