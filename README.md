# Olist product analytics: what should the team fix first?

A product analysis of about 99k orders (2016–2018) from Olist, a Brazilian marketplace, using SQL (DuckDB) and Python.

## Decision
**Fix partial-delivery visibility first as a quick win, and run the lateness fixes alongside it.**

1. **Show partial deliveries honestly:** parcel-level tracking, "arrives in N parcels", and "delivered" only when everything has arrived.
2. **Warn customers before a parcel is late**, proven with an A/B test (designed, not run).
3. **Warn and rank sellers** on missed handover deadlines and bad reviews on on-time orders, not on lateness.

The goal is better review scores and seller reputation. **It is not retention:** the data gives no sign that better delivery would fix that.

Full user stories, acceptance criteria and test design: [docs/recommendations.md](docs/recommendations.md).

## Key numbers
| | |
|---|---|
| Good order rate (on time and rated 4–5), the north star | **77.2%** |
| Delivered late | 6.8% |
| Average stars, late vs on time | **2.27 vs 4.29** |
| 1–2 star reviews associated with lateness | about 27% |
| Multi-item complaints about missing or partial delivery (sampled, on-time orders) | **79%** |
| Customers who order again within 180 days | 2.0% |

## Method
| Step | What was done | Write-up |
|---|---|---|
| Framing | North star, guardrails (non-delivery rate, promised delivery time), definitions | [framing](docs/framing.md) |
| Order lifecycle | Time spent in approval, seller handling and carrier transit | [funnel](docs/funnel.md) |
| Retention | Monthly first-order cohorts; repeat after good and not-good first orders | [cohorts](docs/cohorts.md) |
| Lateness and reviews | Late vs on-time orders compared within category, state and price band, with bootstrap intervals | [lateness](docs/lateness.md) |
| Sellers and comments | Concentration, year-to-year persistence, 250 review comments classified | [sellers](docs/sellers.md) |
| Recommendations | Backtest of the alert trigger, sample size, user stories | [recommendations](docs/recommendations.md) |

## Findings
- **Late orders lose their time in transit.** Median transit is 26.2 days for late orders and 7.0 for on-time ones.
- **Distance is not the whole story.** Far regions already get later promised dates, and most late orders are in the Southeast.
- **The review gap survives controls.** Late orders get 52.8 points more 1–2 star reviews than comparable on-time orders (95% CI 51.8 to 53.8).
- **Most bad reviews are not about lateness.** About two thirds come from orders that arrived on time.
- **Multi-item orders are a distinct problem.** On time, they get 1–2 stars 21.0% of the time with one seller and 46.9% with several, against 7.5% for one item.
- **Seller lateness persists only weakly; missed handovers persist strongly** (21.7% vs 6.4% the next year).
- **Good first orders go with only slightly higher repeat** (+0.23 points; significant at 90 days, not at 180).

## Limits
- **No experiment was run.** The A/B test is a design.
- **Associations, not causes.** The data is observational.
- **No web, session or cart data**, so nothing here measures conversion.
- No carrier or parcel records, so the split-shipment explanation is a hypothesis.
- Comment labels are AI-assigned and spot-checked by the author on 5 examples.
- The data ends in 2018.
- A regression cross-check of the lateness comparison is a possible next step.

## How to run
Developed on Windows with Python 3.14.

1. Download the [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) and put the CSV files in `data\`. The data is not included here.
2. Set up and load:
   ```powershell
   python -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   .venv\Scripts\python load_db.py
   ```
3. Run any analysis:
   ```powershell
   .venv\Scripts\python framing.py
   .venv\Scripts\python funnel.py
   .venv\Scripts\python cohorts.py
   .venv\Scripts\python lateness.py
   .venv\Scripts\python sellers.py
   .venv\Scripts\python comment_sample.py --summary
   .venv\Scripts\python ab_design.py
   .venv\Scripts\python simulate_ab.py
   ```

## How this was built
Built with Claude Code. I made the product calls, such as the north star, definitions, priorities and test choices. The AI wrote the analysis code and drafted the documents, made the remaining design calls near the end, and labelled the review comments. The working rules it followed are in [CLAUDE.md](CLAUDE.md).

## Next
- **AI analyst (not built):** plain-English questions answered with read-only SQL, with guardrails (SELECT only, row limits, table allowlist) and a 30-question accuracy test.
- A regression cross-check, and a second labeller for the comments.
