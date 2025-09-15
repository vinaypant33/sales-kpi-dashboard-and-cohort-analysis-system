"""Synthetic B2B sales: customers, orders and monthly revenue targets.

Orders arrive as one CSV per month in a landing folder, the way an export from
a sales system would, so the refresh workflow has something to pick up
incrementally. Customers are acquired every month, buy with a probability that
decays with age (slower for larger accounts), and spend more in Q4.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd

SEGMENTS = {
    # new customers per month, monthly buy probability at month 0, decay per month, order size scale
    "SMB": (70, 0.60, 0.060, 1.0),
    "Mid-Market": (22, 0.70, 0.035, 3.5),
    "Enterprise": (5, 0.85, 0.020, 12.0),
}
REGIONS = ["North America", "EMEA", "APAC", "LATAM"]
REGION_P = [0.45, 0.30, 0.17, 0.08]
CHANNELS = ["direct", "partner", "online"]
PRODUCTS = {  # list price, unit cost
    "Hardware": (420.0, 310.0),
    "Software": (260.0, 45.0),
    "Services": (950.0, 560.0),
    "Support": (180.0, 70.0),
}
SEASON = {1: 0.85, 2: 0.9, 3: 1.05, 4: 0.95, 5: 0.95, 6: 1.05, 7: 0.85, 8: 0.85, 9: 1.05,
          10: 1.05, 11: 1.15, 12: 1.3}


def generate(start: str = "2023-01", months: int = 30, seed: int = 21) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    periods = pd.period_range(start, periods=months, freq="M")
    customers, orders = [], []
    next_customer, next_order = 1, 100001
    growth = 1.0

    pool: list[dict] = []
    for m, period in enumerate(periods):
        growth *= 1.012
        for seg, (new_rate, p0, decay, scale) in SEGMENTS.items():
            for _ in range(rng.poisson(new_rate * growth)):
                cust = {
                    "customer_id": f"C{next_customer:05d}", "segment": seg,
                    "region": rng.choice(REGIONS, p=REGION_P),
                    "channel": rng.choice(CHANNELS, p=[0.5, 0.3, 0.2] if seg != "SMB" else [0.2, 0.3, 0.5]),
                    "acquired": m, "p0": p0 * rng.uniform(0.8, 1.1), "decay": decay * rng.uniform(0.7, 1.4),
                    "scale": scale * rng.lognormal(0, 0.4),
                }
                next_customer += 1
                pool.append(cust)
                customers.append({k: cust[k] for k in ("customer_id", "segment", "region", "channel")}
                                 | {"created_at": str(period.start_time.date())})

        for cust in pool:
            age = m - cust["acquired"]
            p_buy = 1.0 if age == 0 else cust["p0"] * math.exp(-cust["decay"] * age)
            if rng.random() > p_buy:
                continue
            for _ in range(1 + rng.poisson(0.4 * SEASON[period.month])):
                product = rng.choice(list(PRODUCTS), p=[0.3, 0.35, 0.15, 0.2])
                price, cost = PRODUCTS[product]
                qty = max(1, int(rng.poisson(cust["scale"] * SEASON[period.month] * 2)))
                discount = float(rng.choice([0, 0, 0.05, 0.1, 0.15, 0.2],
                                            p=[.35, .2, .2, .12, .08, .05]))
                if cust["channel"] == "partner":
                    discount = min(discount + 0.05, 0.3)
                day = int(rng.integers(1, period.days_in_month + 1))
                orders.append({
                    "order_id": f"SO{next_order}", "order_date": f"{period}-{day:02d}",
                    "customer_id": cust["customer_id"], "product_line": product, "quantity": qty,
                    "unit_price": price, "discount_pct": round(discount, 2), "unit_cost": cost,
                    "status": "cancelled" if rng.random() < 0.03 else "completed",
                })
                next_order += 1

    orders_df = pd.DataFrame(orders).sort_values(["order_date", "order_id"]).reset_index(drop=True)
    customers_df = pd.DataFrame(customers)

    seg_of = customers_df.set_index("customer_id")["segment"]
    o = orders_df[orders_df["status"] == "completed"].assign(
        month=orders_df["order_date"].str[:7], segment=lambda d: d["customer_id"].map(seg_of),
        revenue=lambda d: d["quantity"] * d["unit_price"] * (1 - d["discount_pct"]))
    actual = o.groupby(["month", "segment"])["revenue"].sum()

    # targets: a rolling plan set from the run rate of the three months before,
    # adjusted for the month's seasonality and an 8% stretch, rounded like a
    # finance plan; the first quarter has no run rate, so it lands within +/-8%
    targets = []
    for i, period in enumerate(periods):
        for seg in SEGMENTS:
            if i >= 3:
                history = [actual.get((str(period - k), seg), 0.0) / SEASON[(period - k).month]
                           for k in (1, 2, 3)]
                base = sum(history) / 3 * SEASON[period.month] * 1.08
            else:
                base = actual.get((str(period), seg), 0.0) * rng.uniform(0.92, 1.08)
            targets.append({"month": str(period), "segment": seg, "revenue_target": round(base, -3)})
    return {"orders": orders_df, "customers": customers_df, "targets": pd.DataFrame(targets)}


def write_landing(data: dict[str, pd.DataFrame], landing: str | Path) -> list[Path]:
    """One orders file per month plus full customer and target extracts."""
    landing = Path(landing)
    landing.mkdir(parents=True, exist_ok=True)
    written = []
    orders = data["orders"]
    for month, part in orders.groupby(orders["order_date"].str[:7]):
        path = landing / f"orders_{month}.csv"
        part.to_csv(path, index=False)
        written.append(path)
    data["customers"].to_csv(landing / "customers.csv", index=False)
    data["targets"].to_csv(landing / "targets.csv", index=False)
    return written
