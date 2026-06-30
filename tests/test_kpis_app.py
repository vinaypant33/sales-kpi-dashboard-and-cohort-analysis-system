import pytest

from kpiboard import kpis
from kpiboard.app import create_app, fmt, fmt_delta
from kpiboard.charts import money, nice_ceiling


def test_overview_deltas(db):
    conn, _ = db
    month = kpis.months(conn)[-1]
    data = kpis.overview(conn, month)
    rev = next(t for t in data["tiles"] if t["key"] == "revenue")
    df = kpis.monthly(conn).set_index("month")["revenue"]
    prev = df.index[df.index.get_loc(month) - 1]
    assert rev["mom"] == pytest.approx(df[month] / df[prev] - 1)
    assert rev["yoy"] is not None  # 15 months of data: last month has a year-ago month


def test_first_month_has_no_deltas(db):
    conn, _ = db
    data = kpis.overview(conn, kpis.months(conn)[0])
    assert all(t["mom"] is None and t["yoy"] is None for t in data["tiles"])


def test_segment_table_shares_sum_to_one(db):
    conn, _ = db
    t = kpis.segment_table(conn, kpis.months(conn)[-1])
    assert t[t["segment"] != "All"]["share"].sum() == pytest.approx(1.0)


def test_unknown_segment_is_rejected(db):
    conn, _ = db
    with pytest.raises(ValueError):
        kpis.monthly(conn, "Robert'); DROP TABLE fct_orders;--")


def test_cohort_grid_shape(db):
    conn, _ = db
    grid = kpis.cohort_grid(conn, "All", max_age=6)
    assert list(grid.columns) == ["size", *range(7)]
    assert (grid[0] == 1).all()


def test_formatting_helpers():
    assert money(1_250_000) == "$1.2M" and money(950) == "$950"
    assert fmt(0.4363, "pct") == "43.6%" and fmt_delta(0.012, "pct") == "+1.2 pt"
    assert nice_ceiling(3.7e6) == 4e6


@pytest.fixture()
def client(db, landing):
    _, path = db
    app = create_app(path, landing)
    app.config["TESTING"] = True
    return app.test_client()


@pytest.mark.parametrize("url", ["/", "/?segment=Enterprise", "/segments", "/cohorts",
                                 "/cohorts?segment=SMB&metric=revenue_retention", "/health"])
def test_pages_render(client, url):
    r = client.get(url)
    assert r.status_code == 200
    assert b"<svg" in r.data or b"<table" in r.data
    assert b"cdn" not in r.data.lower()


def test_bad_parameters_return_404(client):
    assert client.get("/?month=1999-01").status_code == 404
    assert client.get("/cohorts?segment=Nope").status_code == 404


def test_api(client):
    months = client.get("/api/months").get_json()
    assert months == sorted(months)
    ov = client.get(f"/api/overview?month={months[-1]}&segment=SMB").get_json()
    assert ov["segment"] == "SMB" and len(ov["tiles"]) == 8
    assert client.get("/api/cohorts?metric=nope").status_code == 400


def test_refresh_endpoint_logs_a_run(client):
    r = client.post("/refresh")
    assert r.status_code == 302 and "status=ok" in r.headers["Location"]
    assert b"#2" in client.get("/health").data
