import shutil

import pandas as pd
import pytest

from kpiboard.checks import overall_status, parse, run_checks
from kpiboard.load import connect, load_landing
from kpiboard.models import build, manifest
from kpiboard.refresh import history, refresh


def test_manifest_models_exist_and_are_unique():
    spec = manifest()
    assert len({m["name"] for m in spec}) == len(spec)
    assert {"fct_orders", "mart_monthly_kpis", "mart_cohort_retention"} <= {m["name"] for m in spec}


def test_fact_revenue_matches_generated_orders(db, data):
    conn, _ = db
    o = data["orders"][data["orders"]["status"] == "completed"]
    expected = (o["quantity"] * o["unit_price"] * (1 - o["discount_pct"])).sum()
    total = conn.execute("SELECT SUM(net_revenue) FROM fct_orders").fetchone()[0]
    assert total == pytest.approx(expected, rel=1e-6)


def test_segments_add_up_to_all(db):
    conn, _ = db
    k = pd.read_sql_query("SELECT * FROM mart_monthly_kpis", conn)
    parts = k[k["segment"] != "All"].groupby("month")[["revenue", "orders", "active_customers"]].sum()
    whole = k[k["segment"] == "All"].set_index("month")[["revenue", "orders", "active_customers"]]
    pd.testing.assert_frame_equal(parts.round(2), whole.round(2), check_dtype=False)


def test_new_plus_returning_is_active(db):
    conn, _ = db
    bad = conn.execute("SELECT COUNT(*) FROM mart_monthly_kpis "
                       "WHERE new_customers + returning_customers != active_customers").fetchone()[0]
    assert bad == 0


def test_cohort_month_zero_is_full_retention(db):
    conn, _ = db
    m0 = pd.read_sql_query("SELECT * FROM mart_cohort_retention WHERE months_since = 0", conn)
    assert (m0["customer_retention"] == 1).all() and (m0["revenue_retention"] == 1).all()
    sizes = m0[m0["segment"] == "All"]["cohort_size"].sum()
    customers = conn.execute("SELECT COUNT(DISTINCT customer_id) FROM fct_orders").fetchone()[0]
    assert sizes == customers


def test_all_checks_pass_on_clean_data(db):
    conn, _ = db
    results = run_checks(conn)
    assert len(results) == len(parse()) and overall_status(results) == "ok"


def test_second_refresh_skips_loaded_files(db, landing):
    conn, _ = db
    before = conn.execute("SELECT COUNT(*) FROM raw_orders").fetchone()[0]
    result = refresh(conn, landing)
    assert result["loaded"] == [] and len(result["skipped"]) == 15
    assert conn.execute("SELECT COUNT(*) FROM raw_orders").fetchone()[0] == before
    assert [r["run_id"] for r in history(conn)] == [2, 1]


def test_incremental_files_are_picked_up(tmp_path, landing):
    partial = tmp_path / "partial"
    partial.mkdir()
    for f in landing.iterdir():
        if not f.name.startswith("orders_") or f.name < "orders_2023-06":
            shutil.copy(f, partial / f.name)
    conn = connect()
    first = refresh(conn, partial)
    assert first["latest_order"] < "2023-06-01"
    shutil.copy(landing / "orders_2023-06.csv", partial)
    second = refresh(conn, partial)
    assert second["loaded"] == ["orders_2023-06.csv"] and second["latest_order"].startswith("2023-06")


def test_redelivered_file_replaces_its_rows(db, landing):
    conn, _ = db
    path = landing / "orders_2023-03.csv"
    df = pd.read_csv(path)
    df = df.iloc[:-10]  # corrected file with ten fewer orders
    df.to_csv(path, index=False)
    result = load_landing(conn, landing)
    assert result["replaced"] == ["orders_2023-03.csv"]
    n = conn.execute("SELECT COUNT(*) FROM raw_orders WHERE _source_file = 'orders_2023-03.csv'").fetchone()[0]
    assert n == len(df)


def test_duplicate_order_ids_are_deduplicated_in_staging(db, landing):
    conn, _ = db
    conn.execute("INSERT INTO raw_orders SELECT * FROM raw_orders WHERE order_id = "
                 "(SELECT MIN(order_id) FROM raw_orders)")
    build(conn)
    dupes = conn.execute("SELECT COUNT(*) FROM (SELECT order_id FROM fct_orders GROUP BY order_id "
                         "HAVING COUNT(*) > 1)").fetchone()[0]
    assert dupes == 0


def test_checks_catch_negative_revenue(db):
    conn, _ = db
    conn.execute("UPDATE fct_orders SET net_revenue = -1 WHERE rowid = 1")
    results = {r["name"]: r for r in run_checks(conn)}
    assert not results["no_negative_revenue"]["passed"]
    assert overall_status(list(results.values())) == "failed"


def test_bad_landing_file_is_logged_as_error(tmp_path, landing):
    pd.DataFrame({"order_id": ["X1"]}).to_csv(landing / "orders_2099-01.csv", index=False)
    conn = connect()
    with pytest.raises(ValueError, match="missing columns"):
        refresh(conn, landing)
    assert history(conn)[0]["status"] == "error"
