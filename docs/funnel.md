# Order lifecycle: where the delay happens

This follows each order from purchase to review. It is not a conversion funnel: the data has no web, session or cart events.

## Steps reached
| Step | Orders | Share of purchased |
|---|---|---|
| Purchased | 99,441 | 100% |
| Approved | 99,281 | 99.8% |
| Handed to carrier | 97,658 | 98.2% |
| Delivered | 96,470 | 97.0% |

99.3% of delivered orders have a review. Orders that were not delivered average between 1.3 and 2.3 stars, depending on their status.

## Time per stage (median days, delivered orders)
| Stage | On time | Late |
|---|---|---|
| Payment approval | 0.0 | 0.0 |
| Seller handling | 1.8 | 3.1 |
| Carrier transit | 7.0 | 26.2 |

**Transit is where late orders lose the most time.** If transit had taken the median time for its route (seller state to customer state), 85.7% of late orders would have been on time, against 25.1% for seller handling and 4.8% for approval. These shares overlap and are what-if arithmetic, not proof of cause.

Sellers still matter. Orders handed over after the seller's deadline were late 20.9% of the time, against 5.4% otherwise. They are 28% of late orders.

## Distance is not the whole story
| Customer region | Late rate | Late orders | Average promised days |
|---|---|---|---|
| Northeast | 12.8% | 1,142 | 31.3 |
| North | 8.6% | 152 | 38.2 |
| Center-West | 6.6% | 365 | 27.3 |
| Southeast | 6.2% | 4,035 | 22.2 |
| South | 6.0% | 815 | 27.1 |

Far regions already get later dates, and most late orders are in the Southeast. Our reading: the main problem is unreliable transit rather than distance.

## Would a 90th-percentile date per route help?
Each route's 90th percentile was learned from past orders and applied to later ones.

| Tested on orders from | Customers | Promised days: current → p90 | Late rate: current → p90 |
|---|---|---|---|
| Jan 2018 | Northeast | 29.8 → 32.4 | 14.4% → 10.2% |
| Jan 2018 | Other regions | 22.8 → 19.5 | 7.1% → 10.2% |
| May 2018 | Northeast | 29.4 → 33.8 | 7.3% → 4.1% |
| May 2018 | Other regions | 21.3 → 21.1 | 4.1% → 3.1% |

Applied everywhere, the result depends on the period used. In the Northeast it lowered the late rate in both tests, at the cost of promising 2.6 to 4.4 more days. That cost counts against the promised-time guardrail.

## Late customers are often surveyed while still waiting
74.5% of late orders had their review survey dated before delivery, against 0.3% of on-time orders.

| Days late | Surveyed after delivery | Surveyed before delivery |
|---|---|---|
| 1–3 | 3.53 stars (1,466 orders) | 2.38 stars (386 orders) |
| 4–7 | 3.48 stars (163 orders) | 1.96 stars (1,585 orders) |

Scores are lower when the survey went out before the parcel arrived, even for a similar delay. Our reading is that these stars largely measure frustration while waiting. This is an association: survey timing was not randomised, and delays can still differ within each band.

## Candidate fixes
1. **Proactive delay alert** with a new date. This is the candidate for the A/B test.
2. **Ask for the review after delivery.**
3. **Route-level date estimates**, changing promises only for the Northeast.
4. **Flag routes whose transit times blow up.** The data does not identify carriers, so this cannot be done by carrier here.

## Method notes
- Timing figures exclude 1,396 delivered orders (1.4%) with missing or out-of-order timestamps.
- Multi-seller orders use the first item's seller.

Reproduce the numbers with `.venv\Scripts\python funnel.py`.
