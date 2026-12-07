# Olist product analytics

## The product question
On Olist (Brazilian marketplace, ~99k orders 2016–2018), late deliveries average **2.27 stars** vs **4.29** on time, and only **2.0%** of customers order again within 180 days.
**What should the product team fix first, and how would we prove it worked?**

Decided in Phase 1 (details in `docs/framing.md`):
- **Late** = delivered on a later calendar day than the promised date.
- **North star**: good order rate (on time and rated 4–5), 77.2%.
- **Guardrails**: average promised delivery time, non-delivery rate (any status other than `delivered`, measured after the promised date).

Decided in Phase 4 (details in `docs/cohorts.md`):
- **Repeat rate** = ordered again on a later day within 180 days of the first order.
- We fix lateness for **review scores and seller reputation, not retention**.

## Environment
- Windows, PowerShell, VS Code. Venv activation is blocked: always run `.venv\Scripts\python ...`.
- Raw CSVs in `data\` (gitignored). `load_db.py` loads every `data\*.csv` into `olist.duckdb` (gitignored); table names drop the `olist_` prefix and `_dataset` suffix.
- Tables: customers, geolocation, order_items, order_payments, order_reviews, orders, products, sellers, product_category_name_translation.
- Deps: duckdb, pandas (see requirements.txt).

## Phases
1. **Frame**: problem statement, north-star metric, guardrail metric.
2. **Setup**: data folder, venv, DuckDB load (done).
3. **Order-lifecycle funnel**: purchased → approved → shipped → delivered → reviewed, with drop-off and timing at each step.
4. **Cohort retention**: monthly first-order cohorts, repeat-purchase rates.
5. **Lateness vs review score**: effect of being late, controlling for category, region and price.
6. **Sellers and categories**: where lateness and bad reviews concentrate.
7. **Recommendations**: user stories with acceptance criteria, plus an A/B test **design** with sample-size calculation.
8. **AI analyst**: plain-English question → read-only SQL, with guardrails (SELECT only, row limits, table allowlist) and a 30-question accuracy test.
9. **README**: leads with the decision, then evidence, then method.

## Honesty rules
- The funnel is the **order lifecycle**. There is no web, session or cart data: never call it a conversion funnel.
- No experiment exists. The A/B test is **designed, not run**. Never report experiment results.
- Never claim a number that was not computed from this data. Correlation is not causation: say "associated with" unless the design supports more.

## Working rules
- No secrets in the repo. README public-ready, in the style of github.com/tito1894/solana-token-screener.
- **Ask before any commit or push.**
