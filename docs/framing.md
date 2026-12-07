# Problem framing

## Problem
Olist is a Brazilian marketplace; this data covers about 99k orders from 2016 to 2018. Of delivered and reviewed orders, **77.2%** arrived on time and were rated 4 or 5 stars. The rest fell short: they were late, rated 3 stars or lower, or both.

Late orders average **2.27 stars** against **4.29** on time, and **62.4%** of them get 1 or 2 stars against **9.3%**. Only **3.1%** of customers ever order twice. This data does not show that bad deliveries cause the low repeat rate.

**Question:** what should the product team fix first, and how would we prove it worked?

## North star: good order rate
**Share of delivered, reviewed orders that arrived on time and were rated 4 or 5 stars. Baseline: 77.2%.**

| Part of all reviewed orders | Share |
|---|---|
| Good: on time, 4–5 stars | 77.2% |
| On time, 1–3 stars | 16.2% |
| Late, any score | 6.7% |

Fixing lateness alone cannot reach most of the orders that fall short, because most of them were already on time.

### Why not on-time delivery rate?
On-time rate can go up just by promising later dates, without any customer being happier. Good order rate only counts orders that kept the promise **and** left the customer satisfied, so it is harder to game and, we expect, closer to what makes people come back.

If every late order were relabelled on time and review scores stayed the same, on-time rate would rise from 93.3% to 100% (+6.7 points), but good order rate only from 77.2% to 78.9% (+1.7 points). A later promise could also change how customers score, which this calculation does not capture, so the promised-time guardrail is still needed. The link to repeat purchases is an expectation, not yet tested.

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
- **Repeat customer:** a `customer_unique_id` with more than one order, in any status.

## Limits of the north star
- Orders that are never delivered are outside it, which is why non-delivery rate is a guardrail.
- Orders without a review are outside it (0.7% of delivered orders).

Reproduce the numbers with `.venv\Scripts\python framing.py`.
