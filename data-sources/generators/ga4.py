"""GA4 source (stands in for the GA4 -> BigQuery daily events export).

Shaped like the real export: one row per event, `event_date` + `event_timestamp`,
`user_pseudo_id`, traffic source/medium, device. Purchase events carry the real
`order_id`, which is what lets identity resolution (GA4 pseudo-id <-> CRM contact <->
order customer) be demonstrated at all.

Non-converting sessions are generated too — without them there is no funnel and no
conversion rate, only orders.
"""
from __future__ import annotations

import hashlib
from datetime import timedelta

from ._world import DEVICES, GA4_SOURCES, World, rng, write_csv

SYSTEM = "ga4"

# Only the most recent slice gets session-level detail — full 5y of web events would be
# tens of millions of rows for no extra analytical value in a demo.
RECENT_DAYS = 540
NON_CONVERTING_MULTIPLIER = 4  # browse sessions per purchasing session


def generate(w: World) -> None:
    r = rng("ga4")
    cutoff = w.max_date - timedelta(days=RECENT_DAYS)

    pseudo_of: dict[str, str] = {}
    events = []

    def add(ts, pseudo, name, src, med, dev, state, order_id="", value="", product_id="", cat=""):
        events.append([
            ts.date().isoformat(), int(ts.timestamp() * 1_000_000), pseudo, name,
            src, med, dev, state, order_id, value, product_id, cat,
        ])

    converting = 0
    for o in w.orders:
        ts = o["order_purchase_timestamp"]
        if not ts or ts.date() < cutoff:
            continue
        cust = w.cust_by_id.get(o["customer_id"])
        if not cust:
            continue
        uid = cust["customer_unique_id"]
        # md5, not hash(): Python salts the built-in hash per process, so the same
        # person got a fresh pseudo-id on every run and the identity map grew forever.
        pseudo = pseudo_of.setdefault(
            uid, "GA" + hashlib.md5(f"{uid}:ga4".encode()).hexdigest()[:16])
        src, med = r.choice(GA4_SOURCES)
        dev, state = r.choice(DEVICES), cust["customer_state"]
        items = w.items_by_order.get(o["order_id"], [])
        it = items[0] if items else None
        pid = it["product_id"] if it else ""
        cat = (w.prod_by_id.get(pid) or {}).get("category", "") if pid else ""
        value = round(w.order_value(o["order_id"]), 2)

        # A converting session walks the full funnel.
        start = ts - timedelta(minutes=r.randint(4, 40))
        add(start, pseudo, "session_start", src, med, dev, state)
        add(start + timedelta(minutes=1), pseudo, "view_item", src, med, dev, state,
            product_id=pid, cat=cat)
        add(start + timedelta(minutes=3), pseudo, "add_to_cart", src, med, dev, state,
            product_id=pid, cat=cat)
        add(start + timedelta(minutes=6), pseudo, "begin_checkout", src, med, dev, state,
            product_id=pid, cat=cat)
        add(ts, pseudo, "purchase", src, med, dev, state,
            order_id=o["order_id"], value=value, product_id=pid, cat=cat)
        converting += 1

    # Browse-only sessions: these create the funnel denominator.
    pseudos = list(pseudo_of.values()) or ["GA0000000000000000"]
    cats = w.categories or ["unknown"]
    span = (w.max_date - cutoff).days
    for _ in range(converting * NON_CONVERTING_MULTIPLIER):
        day = cutoff + timedelta(days=r.randint(0, max(1, span)))
        ts = __import__("datetime").datetime.combine(
            day, __import__("datetime").time(r.randint(7, 23), r.randint(0, 59)))
        pseudo = r.choice(pseudos) if r.random() < 0.35 \
            else f"GA{r.randrange(10**15, 10**16):016d}"
        src, med = r.choice(GA4_SOURCES)
        dev, state = r.choice(DEVICES), r.choice(["SP", "RJ", "MG", "RS", "PR", "BA", "SC"])
        cat = r.choice(cats)
        add(ts, pseudo, "session_start", src, med, dev, state)
        if r.random() < 0.62:
            add(ts + timedelta(minutes=1), pseudo, "view_item", src, med, dev, state, cat=cat)
            if r.random() < 0.28:
                add(ts + timedelta(minutes=3), pseudo, "add_to_cart", src, med, dev, state, cat=cat)
                if r.random() < 0.35:
                    add(ts + timedelta(minutes=5), pseudo, "begin_checkout",
                        src, med, dev, state, cat=cat)

    write_csv(SYSTEM, "ga4_events",
              ["event_date", "event_timestamp", "user_pseudo_id", "event_name",
               "traffic_source", "traffic_medium", "device_category", "geo_state",
               "order_id", "event_value_brl", "product_id", "product_category"], events)

    write_csv(SYSTEM, "ga4_user_map",
              ["user_pseudo_id", "customer_unique_id"],
              [[p, u] for u, p in sorted(pseudo_of.items())])
