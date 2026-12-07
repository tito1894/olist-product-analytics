# Olist product analytics: what should the team fix first?

A product analysis of about 99k orders (2016–2018) from Olist, a Brazilian marketplace, using SQL (DuckDB) and Python, plus a small [AI analyst](#ai-analyst) with guardrails and a measured accuracy.

## Decision
**Fix partial-delivery visibility first as a quick win, and run the lateness fixes alongside it.**

1. **Show partial deliveries honestly:** parcel-level tracking, "arrives in N parcels", and "delivered" only when everything has arrived.
2. **Warn customers before a parcel is late**, proven with an A/B test (designed, not run).
3. **Warn and rank sellers** on missed handover deadlines and bad reviews on on-time orders, not on lateness.

The goal is better review scores and seller reputation. **It is not retention:** the data gives no sign that better delivery would fix that.

Full user stories, acceptance criteria and test design: [docs/recommendations.md](docs/recommendations.md).

**Headline finding: the later the parcel, the worse the review.**

![Share of 1–2 star reviews by days late: 9.3% on time, 32.1% at 1–3 days, 67.7% at 4–7 days, 79.3% at 8 or more days](docs/img/01_bad_reviews_by_days_late.png)

*Takeaway: 1–2 star reviews go from 9.3% on time to 67.7% at 4–7 days late, which is why customers should be warned early (an association, not proof of cause).*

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

### Order lifecycle: where late orders lose time
![Median days per stage: carrier transit takes 26.2 days for late orders and 7.0 for on-time ones, seller handling 3.1 and 1.8](docs/img/02_stage_time_late_vs_on_time.png)

*Takeaway: the extra time is mostly in carrier transit, so ranking sellers on lateness would target the wrong thing.*

- **Distance is not the whole story.** Far regions already get later promised dates, and most late orders are in the Southeast.

### Multi-item orders: a distinct problem
![Share of 1–2 star reviews on on-time orders: 7.5% for one item, 21.0% for several items from one seller, 46.9% from several sellers](docs/img/03_bad_reviews_by_order_type.png)

*Takeaway: even on time, multi-item orders review far worse, and 79% of their sampled complaints (AI-labelled) are about missing or partial delivery.*

### Reviews, sellers and retention
- **The review gap survives controls.** Late orders get 52.8 points more 1–2 star reviews than comparable on-time orders (95% CI 51.8 to 53.8).
- **Most bad reviews are not about lateness.** About two thirds come from orders that arrived on time.
- **Seller lateness persists only weakly; missed handovers persist strongly** (21.7% vs 6.4% the next year).
- **Good first orders go with only slightly higher repeat** (+0.23 points; significant at 90 days, not at 180).

## AI analyst
Ask a question in plain English; a local model (`qwen2.5-coder:7b` through Ollama) writes the SQL.

```powershell
.venv\Scripts\python analyst.py "How many orders have the status shipped?"
```

**Guardrails.** The model's SQL is treated as untrusted:
- The database is opened read-only, with file and network access switched off.
- Only a single `SELECT` or `WITH` query runs. Anything else is refused.
- Only the nine Olist tables can be queried, with no table functions.
- Results are capped at 200 rows and queries are stopped after 30 seconds.
- A failing query gets one retry, then a clear message.

**Accuracy: 17 of 30 correct.** 30 business questions with reference SQL ([questions](eval/questions.json), [results](eval/results/ollama_qwen2.5-coder_7b.json)), graded by comparing result sets, not SQL text.

| Level | Correct |
|---|---|
| Easy (mostly one table) | 10 / 10 |
| Medium (joins, aggregation per order) | 5 / 10 |
| Hard (team definitions, several steps) | 2 / 10 |

**Where it fails**
- **Counting the wrong thing:** payment rows or items where the question asks about orders; `customer_id` (one per order) where it means a person.
- **Skipping a definition it was given**, such as using one review per order.
- **Wrong joins and columns**, and DuckDB date functions it gets wrong.
- **A retry can hide the error.** Asked about a seller shipping deadline, it first used a column from a table it had not joined, then swapped in the delivery date and returned 0.48% instead of 9.04%.

**Most failures are silent:** 11 of the 13 returned an answer that looks plausible, and only 2 ended in an error message. Retries rescued 1 of 6 failing first attempts. **Use it to draft SQL that someone checks, not to answer questions unsupervised.**

How far to trust the score: it is a single run on 30 questions, with no prompt tuning against them. The questions and reference SQL were written by an AI model, not drawn from real users. One answer counted as wrong had the right month and value in the wrong date format.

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
   .venv\Scripts\python eval\recompute_check.py
   ```
   The last one recomputes two of the AI analyst's reference answers from the raw CSVs, without DuckDB.
4. AI analyst: install [Ollama](https://ollama.com), then:
   ```powershell
   ollama pull qwen2.5-coder:7b
   .venv\Scripts\python eval\run_eval.py
   .venv\Scripts\python -m unittest discover tests
   ```
   The tests use a fake model and a temporary database, so they run without Ollama or the data. Set `ANALYST_MODEL` to change model.

**Optional: redraw the charts.** The images are committed, so this is not needed to read the project. `charts.py` needs matplotlib, which is left out of `requirements.txt` because Windows application control may block it.
```powershell
.venv\Scripts\python -m pip install matplotlib
.venv\Scripts\python charts.py
```

## How this was built
Built with Claude Code. I owned the product decisions; the AI wrote the SQL and Python, ran the analyses and proposed options, and I decided what to keep, what to change and what to ship. The calls that shaped the project:

- **Definitions:** late means after the promised *day*, not timestamp; repeat means a later order within 180 days, which ignores same-day orders and gives everyone the same window (3.1% → 2.0%).
- **Metrics:** "good order" rate as the north star, with promised delivery time and non-delivery rate as guardrails against gaming it.
- **Reframing:** dropped "fix lateness to bring customers back" once the cohorts showed good first orders barely differ in repeat rate.
- **Sellers:** judge them on handover deadlines and on-time-order reviews, which persist and which I judge sellers can control, not on lateness, which mostly builds up in transit.
- **Priorities:** missing-item fix as the quick win, lateness fixes alongside.
- **Test design:** primary analysis on truly late orders, after the simulation showed the first design would be underpowered if only late parcels benefit.

The AI also labelled the review comments (I spot-checked them) and wrote the analyst's test questions (five gold answers were cross-checked against earlier results, two recomputed independently). Its working rules are in [CLAUDE.md](CLAUDE.md).

## Next
- AI analyst: compare a stronger model on the same 30 questions, and add questions from real users.
- A regression cross-check, and a second labeller for the comments.
