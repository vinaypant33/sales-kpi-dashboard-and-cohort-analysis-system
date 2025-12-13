"""Run the data checks in models/checks.sql."""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path

from .load import MODELS

HEADER = re.compile(r"^-- name: (\w+) \| (error|warn)\s*$", re.M)


def parse(path: Path = MODELS / "checks.sql") -> list[dict]:
    text = path.read_text()
    marks = list(HEADER.finditer(text))
    checks = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        sql = text[m.end():end].strip().rstrip(";")
        checks.append({"name": m.group(1), "severity": m.group(2), "sql": sql})
    return checks


def run_checks(conn: sqlite3.Connection, path: Path = MODELS / "checks.sql") -> list[dict]:
    results = []
    for check in parse(path):
        failures = conn.execute(check["sql"]).fetchone()[0]
        results.append({"name": check["name"], "severity": check["severity"], "failures": int(failures),
                        "passed": failures == 0})
    return results


def overall_status(results: list[dict]) -> str:
    if any(not r["passed"] and r["severity"] == "error" for r in results):
        return "failed"
    if any(not r["passed"] for r in results):
        return "warn"
    return "ok"
