# Lateness and review scores

## Question
Do late orders get worse reviews only because they differ in what was bought, where it was sent or what it cost?

## Method: stratification
Orders are grouped into cells with the same product category, customer state and price quartile. Late and on-time orders are compared inside each cell, and the gaps are averaged, weighted by the number of late orders. Confidence intervals come from a bootstrap (200 resamples). The data is 95,824 delivered, reviewed orders, of which 6,381 were late.

Survey timing is deliberately not controlled: an early survey is a consequence of being late, so controlling for it would remove part of what is being measured.

## The gap barely moves
| Comparison | Late orders matched | Extra share of 1–2 star reviews when late (95% CI) | Star gap |
|---|---|---|---|
| No controls | 6,381 | +53.2 points (52.3 to 54.3) | −2.02 |
| Same category, state, price band | 6,293 | +52.8 points (51.8 to 53.8) | −2.00 |
| Also same purchase month | 5,340 | +51.5 points (50.2 to 53.0) | −1.94 |

## Longer delays go with much worse reviews
Same category, state and price band.

| Days late | Extra share of 1–2 star reviews | Star gap |
|---|---|---|
| 1–3 | +22.6 points | −0.99 |
| 4–7 | +57.9 points | −2.16 |
| 8 or more | +69.6 points | −2.57 |

## How much is at stake
If the link were fully causal and late orders were reviewed like comparable on-time ones, the share of 1–2 star reviews would fall by about 3.5 points, **from 12.8% to about 9.3%**. That is a best case.

- Lateness is the largest factor we have measured, associated with about a quarter (27%) of 1–2 star reviews.
- About three quarters are not accounted for by lateness. About two thirds (67.5%) come from orders that arrived on time.
- **Next thing to investigate: the review comments**, to learn what goes wrong with on-time orders.

## What this means for the delay alert
Fire it as soon as a parcel is projected to miss its date, ahead of the jump at 4 or more days late. The threshold trades early warnings against false alarms, and testing has to settle it. This analysis does not show that a warning helps: that is what the [A/B test design](phase7-notes.md) is for.

## Limits
- This is an association. Factors not controlled for, such as the seller or a damaged shipment, could explain part of the gap.
- Possible next step: a regression with the same controls, as a cross-check that can also include more factors.

Reproduce the numbers with `.venv\Scripts\python lateness.py`.
