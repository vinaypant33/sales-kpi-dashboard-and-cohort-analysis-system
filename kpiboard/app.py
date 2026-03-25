"""Flask dashboard over the KPI marts."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from flask import Flask, g, render_template, request

from . import kpis
from .charts import SERIES, curves, donut, heat_color, money, revenue_vs_target
from .refresh import history

NAV = [("overview", "Overview"), ("cohorts", "Cohorts")]


def fmt(value, kind: str) -> str:
    if value is None:
        return "–"
    if kind == "money":
        return money(value)
    if kind == "pct":
        return f"{value:.1%}"
    return f"{value:,.0f}"


def fmt_delta(delta, kind: str) -> str:
    if delta is None:
        return "–"
    if kind == "pct":
        return f"{delta * 100:+.1f} pt"
    return f"{delta:+.1%}"


def create_app(db_path: str | Path, landing: str | Path | None = None) -> Flask:
    app = Flask(__name__)
    app.config.update(DB_PATH=str(db_path), LANDING=str(landing) if landing else None)

    def db() -> sqlite3.Connection:
        if "db" not in g:
            g.db = sqlite3.connect(app.config["DB_PATH"])
        return g.db

    @app.teardown_appcontext
    def close(_exc):
        conn = g.pop("db", None)
        if conn is not None:
            conn.close()

    @app.context_processor
    def globals_():
        runs = history(db(), limit=1)
        return {"nav": NAV, "last_refresh": runs[0] if runs else None, "money": money, "fmt": fmt,
                "fmt_delta": fmt_delta, "segments": kpis.SEGMENTS, "palette": SERIES}

    def selected():
        all_months = kpis.months(db())
        month = request.args.get("month") or all_months[-1]
        segment = request.args.get("segment", "All")
        if month not in all_months or segment not in kpis.SEGMENTS:
            return None
        return all_months, month, segment

    @app.route("/")
    def overview():
        sel = selected()
        if sel is None:
            return render_template("error.html", message="Unknown month or segment"), 404
        all_months, month, segment = sel
        data = kpis.overview(db(), month, segment)
        tr = kpis.trend(db(), segment, last_n=18, until=month)
        mix = kpis.product_mix(db(), month, segment)
        return render_template(
            "overview.html", data=data, months=all_months, mix=mix.to_dict("records"),
            trend_chart=revenue_vs_target(list(tr["month"]), list(tr["revenue"]), list(tr["revenue_target"])),
            mix_chart=donut(list(mix["product_line"]), list(mix["revenue"])))

    @app.route("/cohorts")
    def cohorts():
        segment = request.args.get("segment", "All")
        metric = request.args.get("metric", "customer_retention")
        if segment not in kpis.SEGMENTS or metric not in ("customer_retention", "revenue_retention"):
            return render_template("error.html", message="Unknown segment or metric"), 404
        grid = kpis.cohort_grid(db(), segment, metric)
        ages = [c for c in grid.columns if c != "size"]
        rows = [{"cohort": cohort, "size": int(r["size"]), "values": [r[a] for a in ages]}
                for cohort, r in grid.iterrows()]
        series = {s: list(kpis.retention_curve(db(), s)["retention"]) for s in kpis.SEGMENTS}
        return render_template("cohorts.html", segment=segment, metric=metric, ages=ages, grid=rows,
                               heat=heat_color, curve_chart=curves(series))

    return app
