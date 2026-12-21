"""Shared world state for the multi-source generators.

Every new source system (CRM, GA4, ads, ecom, ERP, WMS, support, pricing, market) is
DERIVED from the orders that already exist in MySQL. That is the whole point: the systems
must agree with each other, because cross-source consistency is what the platform sells.
Independent random draws per source is what produced the incoherent world the evaluation
flagged (promotions that don't move sales, ratings uncorrelated with delivery).

Everything here is seeded. Same seed -> identical output -> golden evals can assert on it.
"""
from __future__ import annotations

import csv
import os
import random
from datetime import date, datetime, timedelta
from pathlib import Path

from sqlalchemy import create_engine, text

SEED = int(os.getenv("OMEGA_SEED", "20260801"))
DATA_SOURCES = Path(__file__).resolve().parents[1]

MYSQL_URL = (
    f"mysql+mysqlconnector://{os.getenv('MYSQL_USER', 'admin')}:"
    f"{os.getenv('MYSQL_PASSWORD', 'admin')}@"
    f"{os.getenv('MYSQL_HOST', 'localhost')}:"
    f"{os.getenv('MYSQL_PORT', '3306')}/"
    f"{os.getenv('MYSQL_DATABASE', 'retail')}"
)

BR_STATES = ["SP", "RJ", "MG", "RS", "PR", "SC", "BA", "DF", "GO", "ES", "PE", "CE",
             "PA", "MT", "MA", "MS", "PB", "PI", "RN", "AL", "SE", "TO", "RO", "AM",
             "AC", "AP", "RR"]

# Rough population share by state — the penetration denominator UC11 needs.
STATE_POPULATION = {
    "SP": 44_400_000, "MG": 21_100_000, "RJ": 17_300_000, "BA": 14_800_000,
    "PR": 11_500_000, "RS": 11_400_000, "PE": 9_600_000, "CE": 9_200_000,
    "PA": 8_700_000, "SC": 7_600_000, "MA": 7_100_000, "GO": 7_100_000,
    "AM": 4_200_000, "ES": 4_100_000, "PB": 4_000_000, "RN": 3_500_000,
    "MT": 3_500_000, "AL": 3_300_000, "PI": 3_300_000, "DF": 3_000_000,
    "MS": 2_800_000, "SE": 2_300_000, "RO": 1_800_000, "TO": 1_600_000,
    "AC": 900_000, "AP": 860_000, "RR": 650_000,
}

CARRIERS = [
    ("CAR-EXPRESS", "Express Log", 0.93, 3),
    ("CAR-STD", "Standard Post", 0.86, 6),
    ("CAR-ECON", "Econo Freight", 0.74, 10),
    ("CAR-REGIO", "Regional Direct", 0.89, 4),
]

AD_CHANNELS = ["google_ads", "facebook_ads", "instagram_ads", "tiktok_ads", "email"]
GA4_SOURCES = [("google", "cpc"), ("facebook", "cpc"), ("google", "organic"),
               ("direct", "(none)"), ("instagram", "social"), ("email", "email")]
DEVICES = ["mobile", "desktop", "tablet"]


def rng(stream: str) -> random.Random:
    """A deterministic RNG per named stream, so adding a generator cannot shift others."""
    return random.Random(f"{SEED}:{stream}")


def engine():
    return create_engine(MYSQL_URL)


def write_csv(system: str, name: str, header: list[str], rows) -> int:
    """Write one source file into data-sources/<system>/<name>.csv."""
    out_dir = DATA_SOURCES / system
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{name}.csv"
    n = 0
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        for r in rows:
            w.writerow(r)
            n += 1
    print(f"  wrote {system}/{name}.csv: {n:,} rows")
    return n


class World:
    """Everything the generators need, read once from MySQL."""

    def __init__(self, conn):
        print("Loading world from MySQL...")
        self.orders: list[dict] = [
            dict(r) for r in conn.execute(text("""
                SELECT order_id, customer_id, order_status,
                       order_purchase_timestamp, order_approved_at,
                       order_delivered_carrier_date, order_delivered_customer_date,
                       order_estimated_delivery_date
                FROM orders
            """)).mappings()
        ]
        self.customers: list[dict] = [
            dict(r) for r in conn.execute(text("""
                SELECT customer_id, customer_unique_id, customer_zip_code_prefix,
                       customer_city, customer_state
                FROM customers
            """)).mappings()
        ]
        self.items: list[dict] = [
            dict(r) for r in conn.execute(text("""
                SELECT order_id, order_item_id, product_id, seller_id, price, freight_value
                FROM order_items
            """)).mappings()
        ]
        self.products: list[dict] = [
            dict(r) for r in conn.execute(text("""
                SELECT p.product_id, p.product_category_name,
                       COALESCE(t.product_category_name_english, p.product_category_name) AS category
                FROM products p
                LEFT JOIN product_category_name_translation t
                  ON t.product_category_name = p.product_category_name
            """)).mappings()
        ]
        self.sellers: list[dict] = [
            dict(r) for r in conn.execute(text(
                "SELECT seller_id, seller_city, seller_state FROM sellers")).mappings()
        ]

        # ── indexes the generators lean on ────────────────────────────────────────
        self.cust_by_id = {c["customer_id"]: c for c in self.customers}
        self.prod_by_id = {p["product_id"]: p for p in self.products}
        self.order_by_id = {o["order_id"]: o for o in self.orders}
        self.items_by_order: dict[str, list[dict]] = {}
        for it in self.items:
            self.items_by_order.setdefault(it["order_id"], []).append(it)

        dates = [o["order_purchase_timestamp"] for o in self.orders
                 if o["order_purchase_timestamp"]]
        self.min_date: date = min(dates).date()
        self.max_date: date = max(dates).date()

        self.categories = sorted({p["category"] for p in self.products if p["category"]})
        print(f"  orders={len(self.orders):,} items={len(self.items):,} "
              f"customers={len(self.customers):,} products={len(self.products):,} "
              f"window={self.min_date}..{self.max_date}")

    # ── derived helpers ──────────────────────────────────────────────────────────
    def order_state(self, order: dict) -> str:
        c = self.cust_by_id.get(order["customer_id"])
        return (c or {}).get("customer_state") or "SP"

    def days_late(self, order: dict) -> float | None:
        """Positive = delivered late. None when not delivered."""
        d, est = order["order_delivered_customer_date"], order["order_estimated_delivery_date"]
        if not d or not est:
            return None
        return (d - est).total_seconds() / 86400.0

    def order_value(self, order_id: str) -> float:
        return sum(float(i["price"]) + float(i["freight_value"])
                   for i in self.items_by_order.get(order_id, []))

    def month_starts(self) -> list[date]:
        out, cur = [], self.min_date.replace(day=1)
        while cur <= self.max_date:
            out.append(cur)
            cur = (cur.replace(day=28) + timedelta(days=4)).replace(day=1)
        return out


def load_world() -> World:
    with engine().connect() as conn:
        return World(conn)


def as_dt(v) -> datetime | None:
    return v if isinstance(v, datetime) else None
