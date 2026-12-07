# Phase 7 notes: delay alert A/B test

**Status: design notes. No experiment has been run.**

## Decided
| Element | Choice |
|---|---|
| Intervention | Proactive delay alert with a new date |
| Entry | The order falls behind its route's normal transit time |
| Randomisation | 50/50, at the moment of entry |
| Primary metric | Share of 1–2 star reviews |
| Secondary metric | Repeat purchase rate (secondary only) |
| Guardrails | Non-delivery rate, promised delivery time |
| Review request | Same timing as today in both groups. Moving it is a separate, later test |

The north star (good order rate) stays the product's overall goal. It is not the test metric, because a late order never counts as good, however the customer is warned.

## To settle in Phase 7
- **What "normal transit time" means.** A median would flag about half of orders; a high percentile flags fewer, later.
- **Promised delivery time as a guardrail.** Entry happens after purchase, so the alert cannot change the original promise. Decide whether to track the new date given in the alert instead.
- **Orders that never reach the carrier** cannot enter under a transit-time trigger.
- **Analysis population.** Compare everyone as randomised, including orders that end up on time or undelivered.
- **Review response rate.** The alert could change who answers, which would affect the primary metric.
- **Sample size** and test duration.
