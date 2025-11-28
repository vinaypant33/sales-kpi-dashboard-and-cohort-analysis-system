-- Landing tables: data as delivered, plus where it came from.
CREATE TABLE IF NOT EXISTS raw_orders (
    order_id      TEXT,
    order_date    TEXT,
    customer_id   TEXT,
    product_line  TEXT,
    quantity      INTEGER,
    unit_price    REAL,
    discount_pct  REAL,
    unit_cost     REAL,
    status        TEXT,
    _source_file  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_raw_orders_file ON raw_orders(_source_file);

CREATE TABLE IF NOT EXISTS raw_customers (
    customer_id TEXT, segment TEXT, region TEXT, channel TEXT, created_at TEXT
);

CREATE TABLE IF NOT EXISTS raw_targets (
    month TEXT, segment TEXT, revenue_target REAL
);

-- One row per landing file ever loaded; a changed checksum means re-delivery.
CREATE TABLE IF NOT EXISTS load_log (
    file       TEXT PRIMARY KEY,
    checksum   TEXT NOT NULL,
    rows       INTEGER NOT NULL,
    loaded_at  TEXT NOT NULL
);

-- One row per refresh run.
CREATE TABLE IF NOT EXISTS refresh_log (
    run_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at      TEXT NOT NULL,
    finished_at     TEXT,
    files_loaded    INTEGER,
    files_replaced  INTEGER,
    fct_rows        INTEGER,
    latest_order    TEXT,
    status          TEXT,
    details         TEXT
);
