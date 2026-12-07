# Problem framing

## Problem
Olist is a Brazilian marketplace; this data covers about 99k orders from 2016 to 2018. Of delivered and reviewed orders, **77.2%** arrived on time and were rated 4 or 5 stars. The rest fell short: they were late, rated 3 stars or lower, or both.

Late orders average **2.27 stars** against **4.29** on time, and **62.4%** of them get 1 or 2 stars against **9.3%**.

Only **2.0%** of customers order again within 180 days. (A simple count of customers with two or more orders gives 3.1%, but it includes people whose orders were all placed on one day.)

**Question:** what should the product team fix first, and how would we prove it worked?

## What fixing lateness is for
**We fix lateness to improve review scores and seller reputation, not retention.** A good first order goes with a slightly higher repeat rate (+0.23 points, clearly above zero at 90 days but not at 180; an association, not proof of cause). Even customers with a good first order rarely return, so better delivery would not fix retention. See [cohorts.md](cohorts.md).

## North star: good order rate
**Share of delivered, reviewed orders that arrived on time and were rated 4 or 5 stars. Baseline: 77.2%.**

| Part of all reviewed orders | Share |
|---|---|
| Good: on time, 4–5 stars | 77.2% |
| On time, 1–3 stars | 16.2% |
| Late, any score | 6.7% |

Fixing lateness alone cannot reach most of the orders that fall short, because most of them were already on time.

### Why not on-time delivery rate?
On-time rate can go up just by promising later dates, without any customer being happier. Good order rate only counts orders that kept the promise **and** left the customer satisfied, so it is harder to game.

If every late order were relabelled on time and review scores stayed the same, on-time rate would rise from 93.3% to 100% (+6.7 points), but good order rate only from 77.2% to 78.9% (+1.7 points). A later promise could also change how customers score, which this calculation does not capture, so the promised-time guardrail is still needed.
## Guardrails
| Guardrail | Cheat it catches | Baseline |
|---|---|---|
| Average promised delivery time (promised date minus purchase date) | Padding the promise so fewer orders count as late | 24.4 days |
| Non-delivery rate (any status other than `delivered`, measured after the promised date) | Cancelling, marking `unavailable` or stalling orders likely to be late | 2.97% |

Non-delivery rate is wider than cancellation rate (`canceled` or `unavailable`, 1.24%): it also catches orders left in a status such as `shipped`, which never count as late.

A longer promised wait may also put buyers off at checkout. A live test should watch checkout conversion, but this dataset has no web, session or cart data, so it cannot be measured here.

## Definitions
- **Late:** delivered on a later calendar day than the promised date. Arriving on the promised day is on time.
- **Review:** one per order, the most recently answered.
- **Repeat rate:** share of customers (`customer_unique_id`) who order again on a later day within 180 days of their first order, in any status. Counts first orders from January 2017 with a full 180 days before 31 August 2018.

## Limits of the north star
- Orders that are never delivered are outside it, which is why non-delivery rate is a guardrail.
- Orders without a review are outside it (0.7% of delivered orders).

Reproduce the numbers with `.venv\Scripts\python framing.py`.
