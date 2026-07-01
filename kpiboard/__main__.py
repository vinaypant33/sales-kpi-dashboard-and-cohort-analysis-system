"""Command line: python -m kpiboard {generate,refresh,check,serve}."""
from __future__ import annotations

import argparse
import sys

from .generate import generate, write_landing
from .load import connect


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="kpiboard", description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate", help="write synthetic landing files")
    g.add_argument("--landing", default="landing")
    g.add_argument("--months", type=int, default=30)
    g.add_argument("--until", help="only write order files up to this month (YYYY-MM), to try incremental refresh")
    g.add_argument("--seed", type=int, default=21)

    r = sub.add_parser("refresh", help="load new landing files, rebuild models, run checks")
    r.add_argument("--db", default="kpi.db")
    r.add_argument("--landing", default="landing")

    c = sub.add_parser("check", help="run the data checks against the current models")
    c.add_argument("--db", default="kpi.db")

    s = sub.add_parser("serve", help="run the dashboard")
    s.add_argument("--db", default="kpi.db")
    s.add_argument("--landing", default="landing", help="enables the Refresh now button")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=5000)

    args = parser.parse_args(argv)

    if args.cmd == "generate":
        data = generate(months=args.months, seed=args.seed)
        if args.until:
            data["orders"] = data["orders"][data["orders"]["order_date"].str[:7] <= args.until]
        files = write_landing(data, args.landing)
        print(f"wrote {len(files)} monthly order files, customers.csv and targets.csv to {args.landing}/")
        return 0

    if args.cmd == "refresh":
        from .refresh import refresh
        conn = connect(args.db)
        result = refresh(conn, args.landing)
        print(f"run #{result['run_id']}: {result['status']} | loaded {len(result['loaded'])}, "
              f"re-delivered {len(result['replaced'])}, skipped {len(result['skipped'])} | "
              f"{result['fct_rows']:,} orders to {result['latest_order']}")
        for check in result["checks"]:
            if not check["passed"]:
                print(f"  {check['severity'].upper()}: {check['name']} ({check['failures']} rows)")
        return 1 if result["status"] == "failed" else 0

    if args.cmd == "check":
        from .checks import overall_status, run_checks
        results = run_checks(connect(args.db))
        for res in results:
            print(f"{'PASS' if res['passed'] else 'FAIL'}  {res['severity']:<5}  {res['name']}  {res['failures']}")
        status = overall_status(results)
        print(status)
        return 1 if status == "failed" else 0

    from .app import create_app
    create_app(args.db, args.landing).run(host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    sys.exit(main())
