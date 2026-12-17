# Sales KPI Dashboard & Cohort Analysis System

An analytics layer for B2B sales: monthly order files land in a folder, an
incremental refresh loads them into SQLite, SQL models build a fact table and
KPI and cohort marts, data checks run, and a Flask dashboard shows the
executive KPIs, segment performance, cohort retention and data health.

**My role:** Data Analyst

## What it does

- **Refresh workflow**: picks up new `orders_YYYY-MM.csv` files, skips files it
  has already loaded (by checksum), replaces re-delivered files, rebuilds every
  model and logs the run with its status.
- **SQL data models** (`models/`): staging views, `fct_orders`, `dim_customer`,
  `mart_monthly_kpis` (month x segment, with targets) and
  `mart_cohort_retention` (customer and revenue retention by acquisition
  cohort), built in manifest order.
- **Data checks**: uniqueness, value ranges and two revenue reconciliations
  (fact to staging, mart to fact) as errors; coverage checks as warnings.
- **Dashboard** (server-rendered, inline SVG charts, no JavaScript libraries or
  CDNs):
  - *Overview*: eight KPI tiles with MoM and YoY deltas, revenue against plan
    for 18 months, product mix with margin, YTD attainment; filter by month and
    segment.
  - *Segments*: SMB, Mid-Market and Enterprise side by side against last month,
    last year and plan.
  - *Cohorts*: pooled retention curves per segment and a customer or revenue
    retention heatmap.
  - *Data health*: refresh runs, model build times, check results and a
    Refresh now button.
  - JSON API: `/api/months`, `/api/overview`, `/api/segments`, `/api/cohorts`.

Model grain, KPI definitions and checks: [`docs/data_model.md`](docs/data_model.md).
Scheduling the refresh: [`docs/operations.md`](docs/operations.md).

## Run it

Python 3.9+ with pandas and Flask (pytest for tests).

```bash
python -m kpiboard generate --landing landing      # 30 months of synthetic order files
python -m kpiboard refresh --db kpi.db --landing landing
python -m kpiboard serve --db kpi.db --landing landing   # http://127.0.0.1:5000
python -m kpiboard check --db kpi.db
python -m pytest -q
```

To see the incremental path, generate up to a month first, refresh, then
generate the rest and refresh again:

```bash
python -m kpiboard generate --landing landing --until 2024-12
python -m kpiboard refresh --db kpi.db --landing landing   # loads 24 files
python -m kpiboard generate --landing landing
python -m kpiboard refresh --db kpi.db --landing landing   # loads 6, skips 24
```

## Layout

```
models/raw_schema.sql        landing tables, load_log, refresh_log
models/manifest.json         build order, materialization and indexes
models/staging/*.sql         typed, de-duplicated sources
models/marts/*.sql           fact, customer dimension, KPI and cohort marts
models/checks.sql            data checks with severity
kpiboard/generate.py         synthetic customers, orders and targets
kpiboard/load.py             checksum-tracked incremental loader
kpiboard/models.py           model builder
kpiboard/checks.py           check runner
kpiboard/refresh.py          refresh workflow and run log
kpiboard/kpis.py             read layer for the dashboard and API
kpiboard/charts.py           SVG charts
kpiboard/app.py              Flask app
kpiboard/templates/, static/ pages and CSS
tests/                       pytest suite (27 tests)
```

## Results on the synthetic data

Default generator (seed 21): 3,567 customers, 30,831 orders over 30 months
(2023-01 to 2025-06), 29,874 completed.

- A full refresh from empty (30 files, 8 models, 8 checks) takes about 2.5
  seconds; a refresh with nothing new skips every file. While building the
  fact table, a join to an un-indexed CTE and view made it take about 100
  seconds; switching to a window function and an indexed staging table brought
  it to 0.25 seconds.
- June 2025: revenue $3.92M (+23% MoM, +50% YoY), gross margin 43.6%, 104% of
  plan; YTD $19.3M against a $20.0M plan (97%).
- 12-month customer retention by acquisition cohort: SMB 26%, Mid-Market 41%,
  Enterprise 51%, all customers 31%.
- All eight checks pass on the generated data. The tests also show they catch
  injected problems (negative revenue, duplicate order ids, a malformed
  landing file).

The figures describe the generator, not a real company.

## Next steps

- Authentication in front of the dashboard and the refresh button
- Port the SQL models to dbt and a warehouse (DuckDB or Postgres) when the
  data outgrows SQLite
- Alerting when a refresh fails or attainment drops below a threshold
