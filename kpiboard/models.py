"""Build the SQL models listed in models/manifest.json, in order.

Each model is a SELECT statement in its own file. Views are cheap and always
current; tables are rebuilt on every run, so the marts are a pure function of
the raw tables. A table model can list `indexes` for the joins that read it.
"""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

from .load import MODELS


def manifest(models_dir: Path = MODELS) -> list[dict]:
    spec = json.loads((models_dir / "manifest.json").read_text())["models"]
    names = [m["name"] for m in spec]
    if len(names) != len(set(names)):
        raise ValueError("duplicate model names in manifest")
    for m in spec:
        if m["materialized"] not in ("view", "table"):
            raise ValueError(f"{m['name']}: materialized must be view or table")
    return spec


def drop_existing(conn: sqlite3.Connection, name: str) -> None:
    """Drop whatever object holds the name. `DROP VIEW IF EXISTS` raises when the
    name is a table, so the type has to be looked up first."""
    row = conn.execute("SELECT type FROM sqlite_master WHERE name = ? AND type IN ('table', 'view')",
                       (name,)).fetchone()
    if row:
        conn.execute(f"DROP {row[0].upper()} {name}")


def build(conn: sqlite3.Connection, models_dir: Path = MODELS) -> list[dict]:
    timings = []
    for m in manifest(models_dir):
        sql = (models_dir / m["path"]).read_text().strip().rstrip(";")
        kind = "VIEW" if m["materialized"] == "view" else "TABLE"
        started = time.perf_counter()
        drop_existing(conn, m["name"])
        conn.execute(f"CREATE {kind} {m['name']} AS {sql}")
        for cols in m.get("indexes", []):
            if kind == "VIEW":
                raise ValueError(f"{m['name']}: views cannot have indexes")
            conn.execute(f"CREATE INDEX ix_{m['name']}_{'_'.join(cols)} ON {m['name']}({', '.join(cols)})")
        rows = conn.execute(f"SELECT COUNT(*) FROM {m['name']}").fetchone()[0]
        timings.append({"model": m["name"], "materialized": m["materialized"], "rows": rows,
                        "seconds": round(time.perf_counter() - started, 3)})
    conn.commit()
    return timings
