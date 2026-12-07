# Sellers and categories: where problems concentrate

Delivered, reviewed orders. Seller measures use single-seller orders.

## Size alone is not the problem
The top 10% of sellers by volume have 68% of orders, 68% of late orders and 70% of 1–2 star reviews.

78 sellers (of 614 with at least 30 orders) are clearly above the average late rate. They have 18% of orders and 31% of late orders. If they performed at average, late orders would fall by about 13%.

## What persists from one year to the next
The worst 10% of sellers on each measure in 2017, followed into 2018 (sellers with at least 20 orders in each year).

| Measure in 2018 | Worst 10% in 2017 | Other sellers |
|---|---|---|
| Late delivery | 9.3% | 8.0% |
| Missed handover deadline | 21.7% | 6.4% |
| 1–2 stars on on-time orders | 18.2% | 8.5% |

## Decision: what to warn and rank sellers on
**Missed handover deadlines and bad reviews on on-time orders, not on-time delivery rate.**

A seller's late rate carries over only weakly, and [most of the delay happens in transit](funnel.md). The other two measures persist and are the ones we judge a seller can control. The data shows the persistence, not the control.

## Categories matter less
Late rates are similar across categories with 1,000 or more orders (4.2% to 8.0%). Office furniture stands out for bad reviews (21.8%, and 18.4% even when on time), but it is only 1.3% of orders.

## Multi-item orders review badly even when on time
| On-time order | Orders | 1–2 star share |
|---|---|---|
| One item | 80,407 | 7.5% |
| Several items, one seller | 7,787 | 21.0% |
| Several sellers | 1,249 | 46.9% |

Multi-item orders are about 10% of on-time orders but 27% of their 1–2 star reviews.

## What the comments say
1–2 star comments on orders delivered on time: a random sample of 150 multi-item orders, plus 100 one-item orders for comparison.

| Complaint type | Multi-item (95% CI) | One item (95% CI) |
|---|---|---|
| Missing or partial delivery | **79%** (72 to 85) | 19% (13 to 28) |
| Damaged or poor quality | 6% (3 to 11) | 33% (25 to 43) |
| Wrong item | 7% (4 to 12) | 20% (13 to 29) |
| Delivery or other | 7% (4 to 12) | 18% (12 to 27) |
| Not as described | 1% (0 to 5) | 10% (6 to 17) |

**Multi-item complaints are mostly about things that did not arrive**, although the order is marked delivered. This holds with one seller (77% of 116 comments) as well as several (88% of 34).

**Labels are AI-assigned and spot-checked by the author on 5 examples.** There was no second full labelling, so treat the shares as indicative. The two groups were shuffled together for labelling, but the text often reveals the group.

Labelling rules: "missing or partial" includes comments saying nothing arrived. A comment fitting several types takes the first of: missing, wrong item, damaged or quality, not as described.

Reproduce the numbers with `.venv\Scripts\python sellers.py` and `.venv\Scripts\python comment_sample.py --summary`. Labels are in [comment_labels.csv](comment_labels.csv).
