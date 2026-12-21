"""
Synthetic retail data generator for the Omega platform (two sources).

Modes:
  bootstrap  Synthesize ~5y of history. Self-contained: if data-sources/raw/ has
             no catalog CSVs (products / sellers / geolocation / categories), they
             are synthesized first, so this works on a fresh clone with no download.
             Source A (MySQL operational): writes the 5 transactional CSVs into
               data-sources/raw/ (loaded to MySQL by mysql/loader.py).
             Source B (drop files): writes baseline.csv per dataset into the drop
               backend (local -> data-sources/google-drive/, gdrive -> Drive),
               derived from the generated orders (attribution + store_sales
               reconcile to real order_ids).
  daily      Reads MAX(order_purchase_timestamp) from MySQL, appends the next
             day(s) of orders into MySQL (created_at/updated_at default = now so
             the watermark cursors pick up the delta), and writes that day's
             Source-B date=YYYY-MM-DD.csv increments to the drop backend.

History ends ~30 days ago so consecutive `daily` ticks catch up toward today.

Usage:
  python data-sources/generate.py --mode bootstrap [--orders 200000] [--years 5]
  python data-sources/generate.py --mode daily [--days 1]
"""

from __future__ import annotations

import argparse
import csv
import math
import os
import random
import sys
import uuid
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = Path(os.getenv("OMEGA_RAW_DIR", str(Path(__file__).parent / "raw")))
sys.path.insert(0, str(REPO_ROOT / "ingestion"))
from drop import DATASETS, get_drop_source

BOOTSTRAP_END_OFFSET_DAYS = 30  # history ends this many days before today

DB_CONFIG = {
    "host": os.getenv("MYSQL_HOST", "localhost"),
    "port": int(os.getenv("MYSQL_PORT", "3306")),
    "user": os.getenv("MYSQL_USER", "admin"),
    "password": os.getenv("MYSQL_PASSWORD", "admin"),
    "database": os.getenv("MYSQL_DATABASE", "retail"),
}

# ── distributions ────────────────────────────────────────────────────────────
STATUS_WEIGHTS = [("delivered", .92), ("shipped", .02), ("canceled", .02),
                  ("unavailable", .01), ("invoiced", .01), ("processing", .01),
                  ("approved", .005), ("created", .005)]
PAYMENT_TYPES = [("credit_card", .75), ("boleto", .19), ("voucher", .04), ("debit_card", .02)]
REVIEW_SCORES = [(5, .57), (4, .19), (3, .08), (2, .04), (1, .12)]
INSTALLMENTS = [1, 1, 1, 1, 2, 2, 3, 4, 6, 8, 10, 12]
CHANNELS = ["google_ads", "facebook_ads", "instagram_ads", "tiktok_ads", "email"]
CAMPAIGN_TYPES = ["acquisition", "loyalty", "seasonal", "retention"]
MONTH_FACTOR = {1: .9, 2: .85, 3: .95, 4: .95, 5: 1.05, 6: 1.0,
                7: 1.0, 8: 1.05, 9: 1.0, 10: 1.1, 11: 1.4, 12: 1.5}
WEEKDAY_FACTOR = {0: 1.05, 1: 1.05, 2: 1.0, 3: 1.0, 4: .95, 5: .85, 6: .9}


def _weighted(choices):
    vals, weights = zip(*choices)
    return random.choices(vals, weights=weights, k=1)[0]


def _fmt(dt):
    return dt.strftime("%Y-%m-%d %H:%M:%S") if dt else None


# ── catalog synthesis (so bootstrap needs no downloaded seed data) ────────────
# The four catalog CSVs below are inputs to load_pools() but are NOT produced by
# bootstrap itself (it only writes the transactional files). On a fresh clone
# with no `make fetch-data`, synthesize them so `make bootstrap` is self-contained.
CATALOG_FILES = ("product_category_name_translation.csv", "olist_geolocation_dataset.csv",
                 "olist_sellers_dataset.csv", "olist_products_dataset.csv",
                 "olist_customers_dataset.csv")

CATEGORIES_PT_EN = [
    ("cama_mesa_banho", "bed_bath_table"), ("beleza_saude", "health_beauty"),
    ("esporte_lazer", "sports_leisure"), ("moveis_decoracao", "furniture_decor"),
    ("informatica_acessorios", "computers_accessories"), ("utilidades_domesticas", "housewares"),
    ("relogios_presentes", "watches_gifts"), ("telefonia", "telephony"),
    ("ferramentas_jardim", "garden_tools"), ("automotivo", "auto"),
    ("brinquedos", "toys"), ("cool_stuff", "cool_stuff"),
    ("perfumaria", "perfumery"), ("bebes", "baby"),
    ("eletronicos", "electronics"), ("papelaria", "stationery"),
    ("fashion_bolsas_e_acessorios", "fashion_bags_accessories"),
    ("pet_shop", "pet_shop"), ("moveis_escritorio", "office_furniture"),
    ("consoles_games", "consoles_games"), ("audio", "audio"),
    ("livros_interesse_geral", "books_general_interest"),
    ("construcao_ferramentas_construcao", "construction_tools_construction"),
    ("alimentos", "food"), ("climatizacao", "air_conditioning"),
    ("instrumentos_musicais", "musical_instruments"), ("eletrodomesticos", "home_appliances"),
    ("casa_conforto", "home_comfort"), ("malas_acessorios", "luggage_accessories"),
    ("agro_industria_e_comercio", "agro_industry_and_commerce"),
]

# (city, state, approximate lat/lng centroid) — used to seed geolocation + zips.
BR_CITIES = [
    ("sao paulo", "SP", -23.55, -46.63), ("rio de janeiro", "RJ", -22.91, -43.17),
    ("belo horizonte", "MG", -19.92, -43.94), ("brasilia", "DF", -15.79, -47.88),
    ("curitiba", "PR", -25.43, -49.27), ("porto alegre", "RS", -30.03, -51.23),
    ("salvador", "BA", -12.97, -38.50), ("fortaleza", "CE", -3.73, -38.52),
    ("recife", "PE", -8.05, -34.88), ("goiania", "GO", -16.69, -49.26),
    ("campinas", "SP", -22.91, -47.06), ("guarulhos", "SP", -23.45, -46.53),
    ("manaus", "AM", -3.12, -60.02), ("belem", "PA", -1.46, -48.50),
    ("niteroi", "RJ", -22.88, -43.10), ("santos", "SP", -23.96, -46.33),
    ("florianopolis", "SC", -27.60, -48.55), ("vitoria", "ES", -20.32, -40.34),
    ("natal", "RN", -5.79, -35.21), ("joao pessoa", "PB", -7.12, -34.88),
]


def _write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def synthesize_catalog(n_products=32000, n_sellers=3000, n_zips=25000, n_geo_customers=20000):
    """Write the catalog CSVs load_pools() needs, when raw/ has no downloaded data."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    print(f"No seed catalog in {RAW_DIR} — synthesizing products/sellers/geo ...")

    _write_csv(RAW_DIR / "product_category_name_translation.csv",
               ["product_category_name", "product_category_name_english"], CATEGORIES_PT_EN)

    # Zip prefixes are 5-digit in the Olist schema; spread them across the cities.
    zips = []
    for i in range(n_zips):
        city, state, lat, lng = BR_CITIES[i % len(BR_CITIES)]
        zips.append((f"{random.randint(1000, 99999):05d}", city, state,
                     round(lat + random.uniform(-.35, .35), 5),
                     round(lng + random.uniform(-.35, .35), 5)))
    _write_csv(RAW_DIR / "olist_geolocation_dataset.csv",
               ["geolocation_zip_code_prefix", "geolocation_lat", "geolocation_lng",
                "geolocation_city", "geolocation_state"],
               [(z, lat, lng, city, state) for z, city, state, lat, lng in zips])

    def _rand_place():
        z, city, state, _lat, _lng = random.choice(zips)
        return z, city, state

    _write_csv(RAW_DIR / "olist_sellers_dataset.csv",
               ["seller_id", "seller_zip_code_prefix", "seller_city", "seller_state"],
               [(uuid.uuid4().hex,) + _rand_place() for _ in range(n_sellers)])

    products = []
    for _ in range(n_products):
        cat = random.choice(CATEGORIES_PT_EN)[0]
        products.append((uuid.uuid4().hex, cat,
                         random.randint(20, 70), random.randint(100, 3500), random.randint(1, 6),
                         random.randint(50, 30000), random.randint(7, 105),
                         random.randint(2, 105), random.randint(6, 105)))
    _write_csv(RAW_DIR / "olist_products_dataset.csv",
               ["product_id", "product_category_name", "product_name_lenght",
                "product_description_lenght", "product_photos_qty", "product_weight_g",
                "product_length_cm", "product_height_cm", "product_width_cm"], products)

    # Seed geo pool only — bootstrap overwrites this file with the real customers.
    _write_csv(RAW_DIR / "olist_customers_dataset.csv",
               ["customer_id", "customer_unique_id", "customer_zip_code_prefix",
                "customer_city", "customer_state"],
               [(uuid.uuid4().hex, uuid.uuid4().hex) + _rand_place()
                for _ in range(n_geo_customers)])
    print(f"  synthesized catalog: products={n_products} sellers={n_sellers} zips={n_zips}")


def ensure_catalog():
    if all((RAW_DIR / f).exists() for f in CATALOG_FILES):
        return
    synthesize_catalog()


# ── catalog pools ─────────────────────────────────────────────────────────────
def load_pools():
    """products [(id, category_en)], base_price{id->float}, sellers[id], geo[(zip,city,state)]."""
    xlate = {}
    with open(RAW_DIR / "product_category_name_translation.csv", newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            xlate[r["product_category_name"]] = r["product_category_name_english"]
    products, base_price = [], {}
    with open(RAW_DIR / "olist_products_dataset.csv", newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            pid = r["product_id"]
            cat = xlate.get(r.get("product_category_name", ""), r.get("product_category_name") or "unknown")
            products.append((pid, cat))
            base_price[pid] = round(min(6000.0, max(8.0, random.lognormvariate(math.log(75), 0.9))), 2)
    sellers = []
    with open(RAW_DIR / "olist_sellers_dataset.csv", newline="", encoding="utf-8-sig") as f:
        sellers = [r["seller_id"] for r in csv.DictReader(f) if r.get("seller_id")]
    geo = []
    with open(RAW_DIR / "olist_customers_dataset.csv", newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            geo.append((r["customer_zip_code_prefix"], r["customer_city"], r["customer_state"]))
    return products, base_price, sellers, geo


# ── order event ───────────────────────────────────────────────────────────────
def _gen_order(purchase_dt, person, products, base_price, sellers):
    oid, cid = uuid.uuid4().hex, uuid.uuid4().hex
    cu_id, zip_code, city, state = person
    status = _weighted(STATUS_WEIGHTS)
    pts = purchase_dt
    approved = pts + timedelta(minutes=random.randint(10, 120)) if status != "created" else None
    estimated = pts + timedelta(days=random.randint(8, 25))
    carrier = delivered = None
    if status in ("delivered", "shipped"):
        carrier = pts + timedelta(days=random.randint(1, 4))
    if status == "delivered":
        if random.random() < 0.85:
            delivered = pts + timedelta(days=random.randint(3, max(4, (estimated - pts).days - 1)))
        else:
            delivered = estimated + timedelta(days=random.randint(1, 12))

    order_row = (oid, cid, status, _fmt(pts), _fmt(approved), _fmt(carrier), _fmt(delivered), _fmt(estimated))
    customer_row = (cid, cu_id, zip_code, city, state)

    n_items = random.randint(1, 4)
    items, total, item_prods = [], 0.0, []
    ship = pts + timedelta(days=random.randint(2, 6))
    cats = []
    for seq in range(1, n_items + 1):
        pid, cat = random.choice(products)
        price = round(base_price[pid] * random.uniform(0.85, 1.25), 2)
        freight = round(min(120.0, max(5.0, random.lognormvariate(math.log(16), 0.5))), 2)
        total += price + freight
        items.append((oid, seq, pid, random.choice(sellers), _fmt(ship), price, freight))
        item_prods.append(pid)
        cats.append(cat)
    payment_row = (oid, 1, _weighted(PAYMENT_TYPES), random.choice(INSTALLMENTS), round(total, 2))
    review_row = None
    if status == "delivered" and random.random() < 0.95:
        base = delivered or pts
        rc = base + timedelta(days=random.randint(1, 4))
        ra = rc + timedelta(days=random.randint(0, 3))
        review_row = (uuid.uuid4().hex, oid, _weighted(REVIEW_SCORES), "", "", _fmt(rc), _fmt(ra))
    fact = {"oid": oid, "cu": cu_id, "date": pts.date(), "status": status,
            "category": cats[0], "products": item_prods}
    return order_row, customer_row, items, payment_row, review_row, fact


def _daily_counts(start, end, total):
    days = (end.date() - start.date()).days + 1
    weights = []
    for i in range(days):
        d = start + timedelta(days=i)
        w = MONTH_FACTOR[d.month] * WEEKDAY_FACTOR[d.weekday()] * (1 + 0.06 * (i / 365.0))
        weights.append((d, w))
    wsum = sum(w for _, w in weights)
    return [(d, max(0, round(total * w / wsum))) for d, w in weights]


def _pick_person(persons, geo, repeat_rate):
    if persons and random.random() < repeat_rate:
        pool = persons[-50000:] if len(persons) > 50000 else persons
        return random.choice(pool)
    z, c, s = random.choice(geo)
    p = (uuid.uuid4().hex, z, c, s)
    persons.append(p)
    return p


# ── Source A bootstrap (write raw CSVs, return facts) ────────────────────────
RAW_FILES = {
    "olist_orders_dataset.csv": ["order_id", "customer_id", "order_status",
        "order_purchase_timestamp", "order_approved_at", "order_delivered_carrier_date",
        "order_delivered_customer_date", "order_estimated_delivery_date"],
    "olist_customers_dataset.csv": ["customer_id", "customer_unique_id",
        "customer_zip_code_prefix", "customer_city", "customer_state"],
    "olist_order_items_dataset.csv": ["order_id", "order_item_id", "product_id",
        "seller_id", "shipping_limit_date", "price", "freight_value"],
    "olist_order_payments_dataset.csv": ["order_id", "payment_sequential",
        "payment_type", "payment_installments", "payment_value"],
    "olist_order_reviews_dataset.csv": ["review_id", "order_id", "review_score",
        "review_comment_title", "review_comment_message", "review_creation_date",
        "review_answer_timestamp"],
}


def gen_source_a_bootstrap(orders, years, repeat_rate, products, base_price, sellers, geo):
    end = (datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=None)
           - timedelta(days=BOOTSTRAP_END_OFFSET_DAYS))
    start = end - timedelta(days=365 * years)
    plan = _daily_counts(start, end, orders)
    print(f"Source A: synthesizing ~{orders} orders {start.date()} → {end.date()} ...")

    handles = {}
    for fn, header in RAW_FILES.items():

        # closed together below; a per-file context manager cannot express that.
        fh = open(RAW_DIR / fn, "w", newline="", encoding="utf-8")  # noqa: SIM115
        w = csv.writer(fh)
        w.writerow(header)
        handles[fn] = (fh, w)

    seen_customers, persons, facts = set(), [], []
    n = 0
    for d, count in plan:
        for _ in range(count):
            ts = d + timedelta(hours=random.randint(8, 23), minutes=random.randint(0, 59))
            person = _pick_person(persons, geo, repeat_rate)
            o, c, items, pay, rev, fact = _gen_order(ts, person, products, base_price, sellers)
            fact["is_new"] = fact["cu"] not in seen_customers
            seen_customers.add(fact["cu"])
            handles["olist_orders_dataset.csv"][1].writerow(o)
            handles["olist_customers_dataset.csv"][1].writerow(c)
            handles["olist_order_items_dataset.csv"][1].writerows(items)
            handles["olist_order_payments_dataset.csv"][1].writerow(pay)
            if rev:
                handles["olist_order_reviews_dataset.csv"][1].writerow(rev)
            facts.append(fact)
            n += 1
        if n % 25000 < count:
            print(f"  ... {n} orders", end="\r")
    for fh, _ in handles.values():
        fh.close()
    print(f"\nSource A done: orders={n} customers={n} persons={len(persons)} "
          f"(repeat≈{1 - len(persons)/max(1,n):.0%}). CSVs in {RAW_DIR}.")
    return facts, start, end


# ── Source B generators ───────────────────────────────────────────────────────
def gen_campaigns(start, end, categories, n=100):
    rows = []
    span = (end - start).days
    for _ in range(n):
        s = start + timedelta(days=random.randint(0, max(1, span - 30)))
        e = s + timedelta(days=random.randint(20, 180))
        ctype = random.choice(CAMPAIGN_TYPES)
        rows.append((uuid.uuid4().hex, f"{ctype}-{random.choice(CHANNELS)}-{s.year}",
                     ctype, random.choice(CHANNELS), random.choice(categories),
                     s.date().isoformat(), e.date().isoformat(), round(random.uniform(500, 20000), 2)))
    return rows


def gen_campaign_spends(campaigns, until_date):
    """Daily spend per campaign across its active window (~70% active days)."""
    rows = []
    for cid, _name, _t, channel, cat, s, e, _b in campaigns:
        d0 = datetime.fromisoformat(s).date()
        d1 = min(datetime.fromisoformat(e).date(), until_date)
        d = d0
        while d <= d1:
            if random.random() < 0.7:
                impr = random.randint(100, 50000)
                clicks = int(impr * random.uniform(0.01, 0.08))
                conv = int(clicks * random.uniform(0.01, 0.15))
                rows.append((uuid.uuid4().hex, cid, channel, cat, d.isoformat(),
                             round(random.uniform(10, 800), 2), impr, clicks, conv,
                             f"{d.isoformat()}T00:00:00"))
            d += timedelta(days=1)
    return rows


def gen_attribution(facts, campaigns, attribute_rate=0.45):
    """Attribute orders to a campaign active on the order date (prefer category match)."""
    camps = [(c[0], c[4], datetime.fromisoformat(c[5]).date(), datetime.fromisoformat(c[6]).date())
             for c in campaigns]
    rows = []
    for f in facts:
        if random.random() > attribute_rate:
            continue
        active = [c for c in camps if c[2] <= f["date"] <= c[3]]
        if not active:
            continue
        match = [c for c in active if c[1] == f["category"]]
        cid = random.choice(match or active)[0]
        rows.append((uuid.uuid4().hex, f["oid"], cid, f["cu"], f["date"].isoformat(),
                     "true" if f["is_new"] else "false"))
    return rows


def gen_stores(geo, n=15):
    rows = []
    sample = random.sample(geo, min(n, len(geo)))
    for i, (_z, city, state) in enumerate(sample, 1):
        sid = f"STORE-{i:02d}"
        rows.append((sid, f"{city.title()} Store", state, city, state))
    return rows


def gen_store_sales(facts, store_ids):
    """Aggregate order units to (date, store, product); one store per order."""
    agg = defaultdict(int)
    for f in facts:
        store = random.choice(store_ids)
        for pid in f["products"]:
            agg[(f["date"].isoformat(), store, pid)] += 1
    return [(d, s, p, u) for (d, s, p), u in agg.items()]


def gen_inventory_snapshot(store_sales_rows, store_ids, snap_date):
    """Current on-hand for each store's recently-sold products (bounded)."""
    by_store = defaultdict(set)
    for d, s, p, _u in store_sales_rows:
        by_store[s].add(p)
    rows = []
    for s in store_ids:
        prods = list(by_store.get(s, []))[:500] or []
        for p in prods:
            rows.append((snap_date.isoformat(), s, p, random.randint(0, 120)))
    return rows


def gen_product_costs(products, base_price, eff_date):
    rows = []
    for pid, _cat in products:
        rows.append((pid, round(base_price[pid] * random.uniform(0.55, 0.80), 2), eff_date.isoformat()))
    return rows


def gen_promotions(start, end, categories, n=40):
    rows, span = [], (end - start).days
    for _ in range(n):
        s = start + timedelta(days=random.randint(0, max(1, span - 14)))
        e = s + timedelta(days=random.randint(7, 30))
        rows.append((uuid.uuid4().hex, "category", random.choice(categories),
                     s.date().isoformat(), e.date().isoformat(), random.choice([10, 15, 20, 25, 30, 40])))
    return rows


DROP_HEADERS = {
    "campaigns": ["campaign_id", "campaign_name", "campaign_type", "channel",
                  "product_category", "start_date", "end_date", "budget_brl"],
    "campaign_spends": ["spend_id", "campaign_id", "channel", "product_category",
                        "date", "spend_brl", "impressions", "clicks", "conversions", "created_at"],
    "campaign_attribution": ["attribution_id", "order_id", "campaign_id",
                             "customer_unique_id", "attributed_date", "is_new_customer"],
    "stores": ["store_id", "store_name", "region", "city", "state"],
    "inventory_snapshots": ["snapshot_date", "store_id", "product_id", "on_hand_qty"],
    "store_sales": ["sale_date", "store_id", "product_id", "units_sold"],
    "product_costs": ["product_id", "unit_cost", "effective_date"],
    "promotions": ["promo_id", "scope", "target", "start_date", "end_date", "discount_pct"],
}


def run_bootstrap(orders, years, repeat_rate):
    ensure_catalog()
    products, base_price, sellers, geo = load_pools()
    print(f"Catalog: products={len(products)} sellers={len(sellers)} geo={len(geo)}")
    facts, start, end = gen_source_a_bootstrap(orders, years, repeat_rate, products, base_price, sellers, geo)

    categories = sorted({c for _p, c in products})
    drop = get_drop_source()
    print("Source B: clearing stale drop files + writing baselines ...")
    for ds in DATASETS:
        drop.clear(ds)
    campaigns = gen_campaigns(start, end, categories)
    drop.write_baseline("campaigns", DROP_HEADERS["campaigns"], campaigns)
    drop.write_baseline("campaign_spends", DROP_HEADERS["campaign_spends"], gen_campaign_spends(campaigns, end.date()))
    drop.write_baseline("campaign_attribution", DROP_HEADERS["campaign_attribution"], gen_attribution(facts, campaigns))
    stores = gen_stores(geo)
    store_ids = [s[0] for s in stores]
    drop.write_baseline("stores", DROP_HEADERS["stores"], stores)
    store_sales = gen_store_sales(facts, store_ids)
    drop.write_baseline("store_sales", DROP_HEADERS["store_sales"], store_sales)
    drop.write_baseline("inventory_snapshots", DROP_HEADERS["inventory_snapshots"],
                        gen_inventory_snapshot(store_sales, store_ids, end.date()))
    drop.write_baseline("product_costs", DROP_HEADERS["product_costs"], gen_product_costs(products, base_price, start.date()))
    drop.write_baseline("promotions", DROP_HEADERS["promotions"], gen_promotions(start, end, categories))
    print("Source B baselines written. Run `make load` (MySQL) then ingest.")


# ── daily mode ────────────────────────────────────────────────────────────────
def run_daily(days):
    import mysql.connector
    conn = mysql.connector.connect(**DB_CONFIG)
    cur = conn.cursor()
    cur.execute("SELECT MAX(order_purchase_timestamp) FROM orders")
    last = cur.fetchone()[0]
    if last is None:
        print("MySQL `orders` empty — run bootstrap + `make load` first.")
        cur.close()
        conn.close()
        return
    if isinstance(last, str):
        last = datetime.strptime(last, "%Y-%m-%d %H:%M:%S")  # noqa: DTZ007 — MySQL DATETIME is naive
    start = (last + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)

    products, base_price, sellers, geo = load_pools()
    cur.execute("SELECT DISTINCT customer_unique_id, customer_zip_code_prefix, customer_city, "
                "customer_state FROM customers ORDER BY RAND() LIMIT 50000")
    persons = [(r[0], r[1], r[2], r[3]) for r in cur.fetchall()]
    seen = set()  # for is_new within the tick (approximation)
    cur.execute("SELECT COUNT(*) FROM orders")
    total = cur.fetchone()[0]
    cur.execute("SELECT DATEDIFF(MAX(order_purchase_timestamp), MIN(order_purchase_timestamp)) FROM orders")
    span = max(1, cur.fetchone()[0] or 1)
    avg = max(1, round(total / span))

    drop = get_drop_source()
    # dims needed for daily Source B
    _, campaigns = drop.read_rows("campaigns", "baseline.csv")
    camp_tuples = [(c["campaign_id"], c["campaign_name"], c["campaign_type"], c["channel"],
                    c["product_category"], c["start_date"], c["end_date"], c["budget_brl"]) for c in campaigns]
    _, stores = drop.read_rows("stores", "baseline.csv")
    store_ids = [s["store_id"] for s in stores] or ["STORE-01"]

    o_b, c_b, i_b, p_b, r_b = [], [], [], [], []
    for i in range(days):
        d = start + timedelta(days=i)
        count = max(1, round(avg * MONTH_FACTOR[d.month] * WEEKDAY_FACTOR[d.weekday()]))
        day_facts = []
        for _ in range(count):
            ts = d + timedelta(hours=random.randint(8, 23), minutes=random.randint(0, 59))
            person = _pick_person(persons, geo, 0.35)
            o, c, items, pay, rev, fact = _gen_order(ts, person, products, base_price, sellers)
            fact["is_new"] = fact["cu"] not in seen
            seen.add(fact["cu"])
            o_b.append(o)
            c_b.append(c)
            i_b.extend(items)
            p_b.append(pay)
            if rev:
                r_b.append(rev)
            day_facts.append(fact)
        # Source B daily files for this date
        ds = d.date().isoformat()
        drop.write_daily("campaign_spends", ds, DROP_HEADERS["campaign_spends"],
                         gen_campaign_spends_oneday(camp_tuples, d.date()))
        drop.write_daily("campaign_attribution", ds, DROP_HEADERS["campaign_attribution"],
                         gen_attribution(day_facts, camp_tuples))
        ss = gen_store_sales(day_facts, store_ids)
        drop.write_daily("store_sales", ds, DROP_HEADERS["store_sales"], ss)
        drop.write_daily("inventory_snapshots", ds, DROP_HEADERS["inventory_snapshots"],
                         gen_inventory_snapshot(ss, store_ids, d.date()))

    print(f"Inserting {len(o_b)} orders ({start.date()}..+{days-1}d) into MySQL ...")
    conn.autocommit = False
    cur.executemany("INSERT INTO customers (customer_id, customer_unique_id, customer_zip_code_prefix, "
                    "customer_city, customer_state) VALUES (%s,%s,%s,%s,%s)", c_b)
    cur.executemany("INSERT INTO orders (order_id, customer_id, order_status, order_purchase_timestamp, "
                    "order_approved_at, order_delivered_carrier_date, order_delivered_customer_date, "
                    "order_estimated_delivery_date) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)", o_b)
    cur.executemany("INSERT INTO order_items (order_id, order_item_id, product_id, seller_id, "
                    "shipping_limit_date, price, freight_value) VALUES (%s,%s,%s,%s,%s,%s,%s)", i_b)
    cur.executemany("INSERT INTO order_payments (order_id, payment_sequential, payment_type, "
                    "payment_installments, payment_value) VALUES (%s,%s,%s,%s,%s)", p_b)
    if r_b:
        cur.executemany("INSERT INTO order_reviews (review_id, order_id, review_score, "
                        "review_comment_title, review_comment_message, review_creation_date, "
                        "review_answer_timestamp) VALUES (%s,%s,%s,%s,%s,%s,%s)", r_b)
    conn.commit()
    cur.close()
    conn.close()
    print(f"Daily done — orders={len(o_b)} items={len(i_b)} drop files written for {days} day(s).")


def gen_campaign_spends_oneday(campaigns, day):
    rows = []
    for cid, _n, _t, channel, cat, s, e, _b in campaigns:
        if datetime.fromisoformat(s).date() <= day <= datetime.fromisoformat(e).date() and random.random() < 0.7:
            impr = random.randint(100, 50000)
            clicks = int(impr * random.uniform(0.01, 0.08))
            conv = int(clicks * random.uniform(0.01, 0.15))
            rows.append((uuid.uuid4().hex, cid, channel, cat, day.isoformat(),
                         round(random.uniform(10, 800), 2), impr, clicks, conv,
                         f"{day.isoformat()}T00:00:00"))
    return rows


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=["bootstrap", "daily"], default="daily")
    p.add_argument("--orders", type=int, default=200000)
    p.add_argument("--years", type=int, default=5)
    p.add_argument("--repeat-rate", type=float, default=0.35)
    p.add_argument("--days", type=int, default=1)
    args = p.parse_args()
    if args.mode == "bootstrap":
        run_bootstrap(args.orders, args.years, args.repeat_rate)
    else:
        run_daily(args.days)


if __name__ == "__main__":
    main()
