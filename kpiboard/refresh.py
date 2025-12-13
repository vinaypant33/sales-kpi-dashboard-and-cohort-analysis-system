"""The refresh workflow: load new landing files, rebuild the models, log the run.

Run it on a schedule (cron, Task Scheduler, a CI cron job) or from the
dashboard's refresh page. Every run leaves a row in `refresh_log`, so the
dashboard can say how fresh the numbers are.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .checks import overall_status, run_checks
from .load import connect, load_landing
from .models import build


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def refresh(conn: sqlite3.Connection, landing: str | Path) -> dict:
    started = _now()
    run_id = conn.execute("INSERT INTO refresh_log (started_at, status) VALUES (?, 'running')",
                          (started,)).lastrowid
    conn.commit()
    try:
        load = load_landing(conn, landing)
        timings = build(conn)
    except Exception as exc:  # the log should show failed runs too
        conn.rollback()
        conn.execute("UPDATE refresh_log SET finished_at = ?, status = 'error', details = ? WHERE run_id = ?",
                     (_now(), json.dumps({"error": repr(exc)}), run_id))
        conn.commit()
        raise
    checks = run_checks(conn)
    status = overall_status(checks)
    fct_rows, latest = conn.execute("SELECT COUNT(*), MAX(order_date) FROM fct_orders").fetchone()
    details = {"loaded": load["loaded"], "replaced": load["replaced"], "models": timings, "checks": checks}
    conn.execute(
        "UPDATE refresh_log SET finished_at = ?, files_loaded = ?, files_replaced = ?, fct_rows = ?, "
        "latest_order = ?, status = ?, details = ? WHERE run_id = ?",
        (_now(), len(load["loaded"]), len(load["replaced"]), fct_rows, latest, status,
         json.dumps(details), run_id))
    conn.commit()
    return {"run_id": run_id, "status": status, "fct_rows": fct_rows, "latest_order": latest, **load,
            "models": timings, "checks": checks}


def refresh_path(db: str | Path, landing: str | Path) -> dict:
    conn = connect(db)
    try:
        return refresh(conn, landing)
    finally:
        conn.close()


def last_details(conn: sqlite3.Connection) -> dict:
    row = conn.execute("SELECT details FROM refresh_log WHERE details IS NOT NULL "
                       "ORDER BY run_id DESC LIMIT 1").fetchone()
    return json.loads(row[0]) if row else {}


def history(conn: sqlite3.Connection, limit: int = 20) -> list[dict]:
    cur = conn.execute("SELECT run_id, started_at, finished_at, files_loaded, files_replaced, fct_rows, "
                       "latest_order, status FROM refresh_log ORDER BY run_id DESC LIMIT ?", (limit,))
    cols = [c[0] for c in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]
