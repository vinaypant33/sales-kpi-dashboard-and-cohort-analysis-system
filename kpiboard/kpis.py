"""Read-side queries for the dashboard and API: KPI tiles, trends, segments, cohorts.

Everything reads the marts, never the raw tables, so the dashboard shows
exactly what the last successful refresh built.
"""
from __future__ import annotations

import sqlite3

import pandas as pd

SEGMENTS = ["All", "SMB", "Mid-Market", "Enterprise"]
TILES = [
    ("revenue", "Revenue", "money"),
    ("gross_margin", "Gross margin", "money"),
    ("margin_pct", "Margin %", "pct"),
    ("orders", "Orders", "int"),
    ("avg_order_value", "Avg order value", "money"),
    ("active_customers", "Active customers", "int"),
    ("new_customers", "New customers", "int"),
    ("target_attainment", "Target attainment", "pct"),
]


def _check_segment(segment: str) -> str:
    if segment not in SEGMENTS:
        raise ValueError(f"unknown segment {segment!r}")
    return segment


def months(conn: sqlite3.Connection) -> list[str]:
    return [r[0] for r in conn.execute("SELECT DISTINCT month FROM mart_monthly_kpis ORDER BY month")]


def monthly(conn: sqlite3.Connection, segment: str = "All") -> pd.DataFrame:
    return pd.read_sql_query("SELECT * FROM mart_monthly_kpis WHERE segment = ? ORDER BY month",
                             conn, params=(_check_segment(segment),))


def _delta(now: float, before: float | None, kind: str) -> float | None:
    if before is None or pd.isna(before) or pd.isna(now):
        return None
    if kind == "pct":
        return float(now - before)  # percentage points
    return float(now / before - 1) if before else None


def overview(conn: sqlite3.Connection, month: str | None = None, segment: str = "All") -> dict:
    df = monthly(conn, segment).set_index("month")
    month = month or df.index[-1]
    if month not in df.index:
        raise KeyError(f"no data for {month}")
    period = pd.Period(month, "M")
    prev, last_year = str(period - 1), str(period - 12)
    tiles = []
    for col, label, kind in TILES:
        now = df.at[month, col]
        tiles.append({
            "key": col, "label": label, "kind": kind,
            "value": None if pd.isna(now) else float(now),
            "mom": _delta(now, df[col].get(prev), kind),
            "yoy": _delta(now, df[col].get(last_year), kind),
        })
    ytd = df[(df.index >= f"{period.year}-01") & (df.index <= month)]
    return {"month": month, "segment": segment, "tiles": tiles,
            "ytd_revenue": float(ytd["revenue"].sum()),
            "ytd_target": float(ytd["revenue_target"].sum()),
            "ytd_attainment": float(ytd["revenue"].sum() / ytd["revenue_target"].sum())}


def trend(conn: sqlite3.Connection, segment: str = "All", last_n: int = 18,
          until: str | None = None) -> pd.DataFrame:
    df = monthly(conn, segment)
    if until:
        df = df[df["month"] <= until]
    return df.tail(last_n)[["month", "revenue", "revenue_target", "gross_margin", "active_customers",
                            "new_customers"]].reset_index(drop=True)


def segment_table(conn: sqlite3.Connection, month: str) -> pd.DataFrame:
    period = pd.Period(month, "M")
    df = pd.read_sql_query("SELECT * FROM mart_monthly_kpis WHERE month IN (?, ?, ?)", conn,
                           params=(month, str(period - 1), str(period - 12)))
    cur = df[df["month"] == month].set_index("segment")
    prev = df[df["month"] == str(period - 1)].set_index("segment")["revenue"]
    ly = df[df["month"] == str(period - 12)].set_index("segment")["revenue"]
    out = pd.DataFrame({
        "revenue": cur["revenue"],
        "share": cur["revenue"] / cur.at["All", "revenue"],
        "mom": cur["revenue"] / prev.reindex(cur.index) - 1,
        "yoy": cur["revenue"] / ly.reindex(cur.index) - 1,
        "target_attainment": cur["target_attainment"],
        "margin_pct": cur["margin_pct"],
        "avg_order_value": cur["avg_order_value"],
        "active_customers": cur["active_customers"],
        "new_customers": cur["new_customers"],
    })
    return out.reindex([s for s in SEGMENTS if s in out.index]).reset_index()


def product_mix(conn: sqlite3.Connection, month: str, segment: str = "All") -> pd.DataFrame:
    sql = ("SELECT product_line, SUM(net_revenue) AS revenue, SUM(gross_margin) AS gross_margin "
           "FROM fct_orders WHERE order_month = ?")
    params = [month]
    if _check_segment(segment) != "All":
        sql += " AND segment = ?"
        params.append(segment)
    df = pd.read_sql_query(sql + " GROUP BY product_line ORDER BY revenue DESC", conn, params=params)
    df["margin_pct"] = df["gross_margin"] / df["revenue"]
    return df


def cohort_grid(conn: sqlite3.Connection, segment: str = "All", metric: str = "customer_retention",
                max_age: int = 12, last_cohorts: int = 18) -> pd.DataFrame:
    if metric not in ("customer_retention", "revenue_retention"):
        raise ValueError("metric must be customer_retention or revenue_retention")
    df = pd.read_sql_query(
        f"SELECT cohort_month, months_since, cohort_size, {metric} AS value FROM mart_cohort_retention "
        "WHERE segment = ? AND months_since <= ?", conn, params=(_check_segment(segment), max_age))
    grid = df.pivot(index="cohort_month", columns="months_since", values="value").tail(last_cohorts)
    grid = grid.reindex(columns=range(max_age + 1))
    # a cohort that has reached an age but had no buyers then is a real 0, not a gap
    last = pd.Period(months(conn)[-1], "M")
    for cohort in grid.index:
        reached = (last - pd.Period(cohort, "M")).n
        grid.loc[cohort, [a for a in grid.columns if a <= reached and pd.isna(grid.at[cohort, a])]] = 0.0
    sizes = df.drop_duplicates("cohort_month").set_index("cohort_month")["cohort_size"]
    grid.insert(0, "size", sizes.reindex(grid.index))
    return grid


def retention_curve(conn: sqlite3.Connection, segment: str = "All", max_age: int = 12) -> pd.DataFrame:
    """Pooled customer retention by age, counting only cohorts old enough to have reached it."""
    df = pd.read_sql_query("SELECT cohort_month, months_since, cohort_size, active_customers "
                           "FROM mart_cohort_retention WHERE segment = ?", conn, params=(_check_segment(segment),))
    last = pd.Period(months(conn)[-1], "M")
    sizes = df.drop_duplicates("cohort_month").set_index("cohort_month")["cohort_size"]
    rows = []
    for age in range(max_age + 1):
        eligible = [c for c in sizes.index if (last - pd.Period(c, "M")).n >= age]
        active = df[(df["months_since"] == age) & df["cohort_month"].isin(eligible)]["active_customers"].sum()
        rows.append({"age": age, "retention": active / sizes[eligible].sum() if eligible else None,
                     "cohorts": len(eligible)})
    return pd.DataFrame(rows)
