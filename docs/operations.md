# Running the refresh

`python -m kpiboard refresh --db kpi.db --landing landing` is idempotent:

- monthly order files already loaded with the same checksum are skipped;
- a file that comes back with different contents replaces the rows it loaded
  before (a corrected re-delivery);
- `customers.csv` and `targets.csv` are full extracts and are replaced;
- every model is rebuilt from the raw tables, then the checks run.

Exit code is 1 when an error-level check fails, so a scheduler can alert on it.
Each run writes a row to `refresh_log`; the dashboard's sidebar and the Data
health page read it.

## Scheduling

cron (daily at 06:15):

```
15 6 * * * cd /srv/kpiboard && python -m kpiboard refresh --db kpi.db --landing /data/landing >> refresh.log 2>&1
```

Windows Task Scheduler:

```
schtasks /Create /SC DAILY /ST 06:15 /TN kpiboard-refresh ^
  /TR "cmd /c cd /d C:\kpiboard && python -m kpiboard refresh --db kpi.db --landing D:\landing"
```

The dashboard's **Refresh now** button runs the same code. It is meant for a
single-user or internal deployment; behind a shared deployment it should sit
behind authentication or be removed (start the app without `--landing`).

## Serving

`python -m kpiboard serve` uses Flask's development server. For a shared
deployment, run `kpiboard.app:create_app("kpi.db")` under a WSGI server such as
waitress or gunicorn (not installed here).
