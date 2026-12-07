# Recommendations

## Decision
**Ship the partial-delivery fix first as a quick win, and run the lateness fixes alongside it.** Lateness is the bigger problem, but the missing-item fix is cheaper.

| Rank | Recommendation | Potential impact | Effort (judgement) |
|---|---|---|---|
| 1 | Show partial deliveries honestly | About 1,500 historical 1–2 star reviews with a missing-item complaint, roughly 12% of all of them | Low to medium |
| 2 | Warn customers before a parcel is late | Reaches about 15% of shipped orders. Lateness is associated with 27% of 1–2 star reviews. The alert's effect is unknown | Medium |
| 3 | Warn and rank sellers on what they control | 1,345 late orders (21%) above what on-time handover would predict | Medium |

The impact figures are ceilings or reach, not forecasts, and they overlap. Effort has not been estimated with engineers.

## 1. Show partial deliveries honestly
**Evidence.** On-time orders with several items get 1–2 stars far more often (21.0% with one seller, 46.9% with several, against 7.5% for one item). In sampled comments, 79% of multi-item complaints are about missing or partial delivery ([details](sellers.md)). The 1,500 figure applies that share to the 1,920 multi-item 1–2 star reviews with comments.

**User story.** As a customer who ordered several items, I want to know how many parcels to expect and which have arrived, so that I am not told my order is complete when part of it is missing.

**Acceptance criteria**
- Checkout and the confirmation say "arrives in N parcels" when N is more than one.
- Each parcel has its own tracking and status, **including several parcels from one seller**.
- The order shows "delivered" only when every parcel has arrived, and "partially delivered" until then.
- A customer can report a missing item from a partially or fully delivered order.
- The review request names the items it is about.

**How to judge it.** 1–2 star share on multi-item orders, ideally against a randomly held-back group, sized before launch.

**Call made.** Tracking is per parcel, not only per seller: missing items were 77% of complaints on one-seller orders too.

**Risks.** The data has no parcel records, so split shipments are a hypothesis. If items are never sent or are lost, better status makes that visible but does not fix it. A new "partially delivered" status also changes how "delivered" is counted, so the north star and the non-delivery guardrail need the same rule before and after.

## 2. Warn customers before a parcel is late
**Evidence.** 1–2 star reviews rise sharply with the length of the delay, and 74.5% of late orders had their review survey dated before the parcel arrived ([details](lateness.md)). Neither shows that a warning would help, hence the test below.

**User story.** As a customer whose parcel is running late, I want to be told before the promised date and given a realistic new date, so that I can plan around it.

**Acceptance criteria**
- Every parcel in transit is checked daily against past transit times on its route.
- The alert fires once, when at least half of comparable past parcels would have missed the promised date.
- It states a new date: the day by which 80% of comparable parcels had arrived.
- A delivered or cancelled order never receives it.
- Entry and group are logged for both test groups, including customers who are not alerted.

## 3. Warn and rank sellers on what they control
**Evidence.** The worst 10% of sellers for missed handover deadlines in 2017 missed 21.7% in 2018, against 6.4% for others. For 1–2 stars on on-time orders the figures are 18.2% and 8.5%. A seller's late rate carries over only weakly ([details](sellers.md)).

**User story.** As a seller, I want to see my missed handovers and my reviews on on-time orders, with a warning before my ranking drops, so that I can fix the problem.

**Acceptance criteria**
- A dashboard shows both measures over a rolling window, with order counts.
- No warning or ranking change for sellers with fewer than 20 orders in the window.
- A warning comes before any ranking change and names the orders behind it.
- On-time delivery rate is not used, since most delay happens in transit.
- Ranking changes are monitored for their effect on non-delivery rate.

## Also worth doing, not in the top three
- Longer, route-based promised dates for the Northeast only ([backtest](funnel.md)). This counts against the promised-time guardrail.
- Flag routes whose transit times blow up. The data does not identify carriers.
- Test asking for the review after delivery, separately from the alert test.

## A/B test design: delay alert
**This test is designed, not run. There are no results.**

| Element | Design |
|---|---|
| Hypothesis | An early warning with a new date lowers the share of 1–2 star reviews |
| Entry | A parcel in transit reaches a 50% risk of missing its promised date, based on its route's history |
| Randomisation | 50/50 at the moment of entry; a customer keeps the same group for later orders |
| Groups | Alert, or today's experience |
| Primary metric | Share of 1–2 star reviews among entered orders that are reviewed |
| Guardrails | Non-delivery rate; promised delivery time |
| Secondary | Repeat rate within 180 days (far too small an effect to detect here); share of new dates kept |
| Review request | Same timing as today in both groups |
| Significance, power | 5% two-sided, 80% |

### Trigger backtest
Orders bought January to August 2018, using route history from before 2018.

| Risk threshold | Orders entering per month | Share that ended up late | Median warning (all entered) | 1–2 star share |
|---|---|---|---|---|
| 30% | 1,365 | 37% | 6 days | 33.6% |
| **50%** | **969** | **52%** | **3 days** | **43.1%** |
| 70% | 760 | 67% | 2 days | 52.1% |

**Call made: 50%.** It warned 91% of eventually late orders before the promised date, while about half of alerts were false alarms. With route history up to May 2018 and orders from May to August, the figures were 33% late, 81% warned in time and a 23.6% baseline, so the baseline moves a lot between periods. A two-group test cannot say which threshold is best.

### Sample size
Baseline 43.1% of 1–2 star reviews; two-proportion z-test.

| Smallest drop to detect | Reviewed orders per group | Orders to enter in total | Months of enrolment |
|---|---|---|---|
| 3 points | 4,237 | 8,652 | 8.9 |
| **5 points** | **1,514** | **3,092** | **3.2** |
| 10 points | 370 | 756 | 0.8 |

**Call made: design for a 5-point drop**, which needs **about 3,100 entered orders (1,546 per group), about 3 to 4 months of enrolment** at 2018 volume, plus time for the last orders to arrive and be reviewed. Three points would take too long, and 10 would miss smaller useful effects.

### Analysis and decision rule
- Compare everyone as randomised, including false alarms and undelivered orders.
- Check that the groups are the expected 50/50 size and that review response rates match.
- Analyse the primary metric once, at the planned sample size.
- Report orders that arrived on time separately: a false alarm could itself cause annoyance.
- Ship if the 1–2 star share is lower with a 95% interval excluding zero, non-delivery is not clearly higher, and on-time orders are not clearly worse.

### Simulation of the planned analysis
**This is a simulation, not an experiment.** Review outcomes are random draws from an effect we assume. It checks how the analysis behaves and says nothing about whether the alert works.

Each run randomises 3,100 orders 50/50 and applies a two-proportion test; each scenario is repeated 1,000 times.

| Baseline 1–2 star share | Assumed truth | Runs with p < 0.05 | What that rate is |
|---|---|---|---|
| 43.1% (all orders entering) | 5-point drop | 81.8% | Power |
| 43.1% | No effect | 4.0% | False-positive rate |
| 62.4% (late orders) | 5-point drop | 79.7% | Power |
| 62.4% | No effect | 4.7% | False-positive rate |
| 43.1% | 5-point drop for late parcels only (2.6 points overall) | **33.1%** | Power |

- Power and false-positive rate are close to the planned 80% and 5%.
- **A single test can miss a real effect.** The first 62.4% run with a true 5-point drop estimated −2.9 points (95% CI −6.4 to +0.6, p = 0.10). The first no-effect run gave +2.1 points (95% CI −1.4 to +5.5, p = 0.24).
- **Main risk: dilution.** The 3,100 orders are enough only if the drop is 5 points across everyone entering. About half of entries are false alarms, so if only late parcels benefit, they need a drop of nearly 10 points to produce that.

The 62.4% rows show late orders alone. The test cannot select them, because lateness is not known when an order enters.

Reproduce with `.venv\Scripts\python simulate_ab.py`.

### Limits of the design
- **Non-delivery is a weak guardrail at this size:** it can only reliably detect a rise of about 3 points.
- **Promised delivery time cannot be moved by the alert**, because it is set before entry. It serves as a check that the groups are balanced.
- Orders that never reach the carrier cannot enter.
- The new-date rule has not been backtested.

Reproduce the numbers with `.venv\Scripts\python ab_design.py`.
