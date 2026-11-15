# Data model

```mermaid
flowchart LR
    L[landing/*.csv] --> raw_orders & raw_customers & raw_targets
    raw_orders --> stg_orders
    raw_customers --> stg_customers
    raw_targets --> stg_targets
    stg_orders --> fct_orders
    stg_customers --> fct_orders
    stg_customers --> dim_customer
    fct_orders --> dim_customer
    fct_orders --> mart_monthly_kpis
    stg_targets --> mart_monthly_kpis
    fct_orders --> mart_cohort_retention
```

| Model | Type | Grain | Notes |
|---|---|---|---|
| `raw_*` | table | as delivered | `raw_orders._source_file` records the landing file |
| `stg_orders` | view | order | typed, trimmed, de-duplicated (latest load wins), revenue and cost per line |
| `stg_customers` | table | customer | indexed on `customer_id` for the fact join |
| `stg_targets` | view | month x segment | |
| `fct_orders` | table | completed order | customer attributes and acquisition cohort (month of first completed order) |
| `dim_customer` | table | customer | cohort, last order month, orders, lifetime revenue |
| `mart_monthly_kpis` | table | month x segment, plus `All` | revenue, margin, orders, active/new/returning customers, AOV, target, attainment |
| `mart_cohort_retention` | table | cohort x segment x months since | customer and revenue retention |

## KPI definitions

- **Revenue**: net of discount, completed orders only.
- **Gross margin**: revenue minus quantity x unit cost.
- **Active customers**: distinct customers with a completed order in the month.
- **New customers**: active customers whose first completed order is in the month;
  returning = active - new.
- **Average order value**: revenue / completed orders.
- **Target attainment**: revenue / plan for the month and segment (`All` uses the
  sum of segment plans). YTD attainment on the overview sums both sides from
  January to the selected month.
- **MoM / YoY**: relative change against the previous month and the same month a
  year earlier; for percentages (margin %, attainment) the change is in points.
- **Customer retention (cohort, age N)**: share of the cohort with a completed
  order N months after its first. Pooled curves only count cohorts that have
  reached age N.
- **Revenue retention (cohort, age N)**: cohort revenue N months after its first
  month / its first-month revenue. Can exceed 100% when accounts expand.

## Checks (`models/checks.sql`)

Errors fail the refresh status: unique order ids in the fact, no negative
revenue, discounts between 0 and 50%, fact revenue reconciles to staging, KPI
mart reconciles to the fact. Warnings: orders with unknown customers, months
without a target, unexpected status values.
