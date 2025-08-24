"""Incremental load of landing files into the raw tables.

Monthly order files are loaded once and remembered in `load_log` by checksum.
A file that comes back with different contents (a corrected re-delivery)
replaces the rows it loaded before. Customer and target extracts are full
snapshots and are replaced on every load.
"""
from __future__ import annotations

import hashlib
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

MODELS = Path(__file__).resolve().parent.parent / "models"
ORDER_COLUMNS = ["order_id", "order_date", "customer_id", "product_line", "quantity", "unit_price",
                 "discount_pct", "unit_cost", "status"]


def connect(path: str | Path = ":memory:") -> sqlite3.Connection:
    conn = sqlite3.connect(str(path))
    conn.executescript((MODELS / "raw_schema.sql").read_text())
    return conn


def checksum(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_landing(conn: sqlite3.Connection, landing: str | Path) -> dict:
    landing = Path(landing)
    seen = dict(conn.execute("SELECT file, checksum FROM load_log").fetchall())
    loaded, replaced, skipped = [], [], []

    for path in sorted(landing.glob("orders_*.csv")):
        digest = checksum(path)
        if seen.get(path.name) == digest:
            skipped.append(path.name)
            continue
        df = pd.read_csv(path, dtype={"order_id": str, "customer_id": str, "order_date": str})
        missing = set(ORDER_COLUMNS) - set(df.columns)
        if missing:
            raise ValueError(f"{path.name} is missing columns {sorted(missing)}")
        if path.name in seen:
            conn.execute("DELETE FROM raw_orders WHERE _source_file = ?", (path.name,))
            replaced.append(path.name)
        else:
            loaded.append(path.name)
        df[ORDER_COLUMNS].assign(_source_file=path.name).to_sql("raw_orders", conn, if_exists="append",
                                                                 index=False)
        conn.execute("INSERT OR REPLACE INTO load_log VALUES (?, ?, ?, ?)",
                     (path.name, digest, len(df), _now()))

    for name in ("customers", "targets"):
        path = landing / f"{name}.csv"
        if path.exists():
            conn.execute(f"DELETE FROM raw_{name}")
            pd.read_csv(path).to_sql(f"raw_{name}", conn, if_exists="append", index=False)

    conn.commit()
    return {"loaded": loaded, "replaced": replaced, "skipped": skipped}
