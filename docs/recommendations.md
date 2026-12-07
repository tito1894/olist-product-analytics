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
| Hypothesis | An early warning with a new date lowers the share of 1–2 star reviews among customers whose parcel is late |
| Entry | A parcel in transit reaches a 50% risk of missing its promised date, based on its route's history |
| Randomisation | 50/50 at the moment of entry; a customer keeps the same group for later orders |
| Groups | Alert, or today's experience |
| Primary analysis | Share of 1–2 star reviews among **late entered orders**, both groups. Late = not delivered by the original promised date |
| Secondary analysis | Share of 1–2 star reviews among **all entered orders**, both groups |
| Other secondary measures | Repeat rate within 180 days (far too small an effect to detect here); share of new dates kept |
| Guardrails | Non-delivery rate; promised delivery time |
| Review request | Same timing as today in both groups |
| Significance, power | 5% two-sided, 80% |

### Why analysing only late orders is valid
Picking a subgroup using something that happens after randomisation is usually unsafe, because the treatment may change who ends up in it. Here **the alert cannot change whether a parcel is late**: it goes to the customer, not to the seller or carrier, and the original promised date is fixed before entry. So the late orders in the two groups are comparable.

Two safeguards:
- **"Late" includes parcels that never arrive.** If the alert led some customers to cancel, counting only parcels delivered late would remove them from one group.
- **Check that the late share is the same in both groups.** A customer could still react in a way that changes arrival, for example by cancelling early or collecting the parcel. If the shares differ clearly, the primary comparison is not trustworthy and the all-entries result is the one to read.

False alarms are left out of the primary analysis but still receive the alert, so the secondary analysis and the on-time orders must be checked for harm.

### Trigger backtest
Orders bought January to August 2018, using route history from before 2018.

| Risk threshold | Orders entering per month | Share delivered late | Median warning (all entered) | 1–2 star share (all entered) |
|---|---|---|---|---|
| 30% | 1,365 | 37% | 6 days | 33.6% |
| **50%** | **969** | **52%** | **3 days** | **43.1%** |
| 70% | 760 | 67% | 2 days | 52.1% |

**Call made: 50%.** It warned 91% of orders delivered late before the promised date, while many alerts were false alarms. With route history up to May 2018 and orders from May to August, 33% were delivered late and 81% of those were warned in time. A two-group test cannot say which threshold is best.

### Sample size and enrolment
At the 50% threshold, 60.7% of entered orders miss the original date (including those never delivered), and 64.3% of their reviews are 1–2 stars.

| Smallest drop to detect among late orders | Reviewed late orders per group | Orders to enter in total | Months of enrolment |
|---|---|---|---|
| 3 points | 4,073 | 13,814 | 14.3 |
| **5 points** | **1,481** | **5,023** | **5.2** |
| 10 points | 378 | 1,282 | 1.3 |

**Call made: design for a 5-point drop. Enrol until each group has 1,481 reviewed late orders**: about 5,000 entered orders, or **about 5 months** at early-2018 volume, plus time for the last orders to arrive and be reviewed.

**The cost is longer enrolment.** Sizing on all entered orders would take about 3,100 orders and 3 months, but only if the drop applied to everyone entering. It also depends on how often parcels are late: in the quieter May to August 2018 period the late share was 39.0%, and the same target needs about 8,300 orders, or **nearly 10 months**.

### Analysis and decision rule
- Compare orders in the group they were randomised to.
- Check the 50/50 group sizes, the late share and the review response rate in each group.
- Analyse once, when the target number of late orders is reached.
- Report orders that arrived on time separately: a false alarm could itself cause annoyance.
- Ship if the primary share is lower with a 95% interval excluding zero, non-delivery is not clearly higher, and neither all entered orders nor on-time orders are clearly worse.

### Simulation of the planned analysis
**This is a simulation, not an experiment.** Review outcomes are random draws from an effect we assume. It checks how the analysis behaves and says nothing about whether the alert works.

Each run randomises 5,023 orders 50/50, applies a two-proportion test to both analyses, and is repeated 1,000 times. The alert is assumed to affect late orders only.

| Assumed truth | Analysis | Runs with p < 0.05 | What that rate is |
|---|---|---|---|
| 5-point drop on late orders | Primary: late orders | **78.2%** | Power |
| 5-point drop on late orders (3.0 points across all entries) | Secondary: all entries | 53.8% | Power |
| No effect | Primary: late orders | 5.0% | False-positive rate |
| No effect | Secondary: all entries | 5.2% | False-positive rate |

- The primary analysis has close to the planned 80% power and 5% false-positive rate.
- With the same orders, looking at all entries would miss this effect almost half the time. A non-significant secondary result is therefore not evidence against the alert.
- A single run is noisy: the first one with a true 5-point drop estimated −3.9 points (95% CI −7.4 to −0.4).

Reproduce with `.venv\Scripts\python simulate_ab.py`.

### Limits of the design
- **The result applies to late parcels.** It does not by itself show that alerting is good for everyone who receives it.
- **Non-delivery is a weak guardrail:** at about 5,000 orders it can only reliably detect a rise of about 2 points.
- **Promised delivery time cannot be moved by the alert**, because it is set before entry. It serves as a check that the groups are balanced.
- Orders that never reach the carrier cannot enter.
- The new-date rule has not been backtested.

Reproduce the numbers with `.venv\Scripts\python ab_design.py`.
