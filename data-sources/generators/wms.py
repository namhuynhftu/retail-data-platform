"""WMS / 3PL source (stands in for ShipStation / Flexport / carrier webhooks).

Adds the shipment layer UC09/UC10 need: carrier, promised vs actual dates, scan-level
tracking events, and an explicit `days_late`. Shipment dates are taken from the REAL
order lifecycle timestamps, so lateness here is the same lateness the orders show —
the two systems cannot disagree.

Also emits inventory movements, from which snapshots are derived (rather than snapshots
being drawn independently, which is what made the old inventory unusable).
"""
from __future__ import annotations

from datetime import timedelta

from ._world import CARRIERS, World, rng, write_csv

SYSTEM = "wms"

EVENT_TYPES = ["label_created", "picked_up", "in_transit", "out_for_delivery", "delivered"]
DELAY_CODES = ["", "", "", "weather", "address_issue", "carrier_backlog", "customs"]


def generate(w: World) -> None:
    r = rng("wms")

    write_csv(SYSTEM, "wms_carriers",
              ["carrier_id", "carrier_name", "base_on_time_rate", "promised_days"],
              [[c[0], c[1], c[2], c[3]] for c in CARRIERS])

    shipments, events = [], []
    for o in w.orders:
        purchased = o["order_purchase_timestamp"]
        if not purchased:
            continue
        carrier = r.choice(CARRIERS)
        shipped = o["order_delivered_carrier_date"]
        delivered = o["order_delivered_customer_date"]
        promised = o["order_estimated_delivery_date"]
        late = w.days_late(o)
        sid = f"SHP-{o['order_id'][:18]}"

        shipments.append([
            sid, o["order_id"], carrier[0], w.order_state(o),
            purchased.isoformat(sep=" "),
            shipped.isoformat(sep=" ") if shipped else "",
            promised.isoformat(sep=" ") if promised else "",
            delivered.isoformat(sep=" ") if delivered else "",
            round(late, 3) if late is not None else "",
            1 if (late is not None and late > 0) else (0 if late is not None else ""),
            "delivered" if delivered else o["order_status"],
            r.choice(DELAY_CODES) if (late or 0) > 0 else "",
        ])

        # Scan events only where the parcel actually moved — keeps the file honest and small.
        if not shipped:
            continue
        stages = [("label_created", purchased), ("picked_up", shipped)]
        if delivered:
            mid = shipped + (delivered - shipped) / 2
            stages += [("in_transit", mid),
                       ("out_for_delivery", delivered - timedelta(hours=6)),
                       ("delivered", delivered)]
        for etype, ts in stages:
            events.append([f"EVT-{sid}-{etype}", sid, o["order_id"], etype,
                           ts.isoformat(sep=" "), w.order_state(o), carrier[0]])

    write_csv(SYSTEM, "wms_shipments",
              ["shipment_id", "order_id", "carrier_id", "destination_state",
               "order_ts", "shipped_ts", "promised_ts", "delivered_ts",
               "days_late", "is_late", "status", "delay_code"], shipments)
    write_csv(SYSTEM, "wms_shipment_events",
              ["event_id", "shipment_id", "order_id", "event_type", "event_ts",
               "state", "carrier_id"], events)

    # ── inventory movements -> daily balance (UC04 needs history, not a latest snapshot) ──
    stores = [(f"STORE-{i:02d}", f"Store {i:02d}") for i in range(1, 16)]
    # Stock the products that actually sell — stocking random SKUs is what made the old
    # inventory 88% zero-velocity and useless for UC04.
    units_sold: dict[str, int] = {}
    for it in w.items:
        units_sold[it["product_id"]] = units_sold.get(it["product_id"], 0) + 1
    top_products = sorted(units_sold, key=lambda p: -units_sold[p])[:400] \
        or [p["product_id"] for p in w.products[:400]]

    movements = []
    span = (w.max_date - w.min_date).days
    for store_id, _name in stores:
        for pid in r.sample(top_products, k=min(120, len(top_products))):
            on_hand = r.randint(20, 300)
            # Content-derived key: a positional counter renumbers on every regeneration, so
            # dedupe-by-id would keep two different movements under one id.
            movements.append([f"MOV-{store_id}-{pid}-{w.min_date.isoformat()}-open",
                              store_id, pid,
                              w.min_date.isoformat(), "opening_balance", on_hand, on_hand])
            d = 0
            while d < span:
                d += r.randint(3, 12)
                if d >= span:
                    break
                day = w.min_date + timedelta(days=d)
                # Sale draws stock down; receipts top it back up when cover gets thin.
                sold = min(on_hand, r.randint(1, 25))
                on_hand -= sold
                movements.append([f"MOV-{store_id}-{pid}-{day.isoformat()}-sale",
                                  store_id, pid,
                                  day.isoformat(), "sale", -sold, on_hand])
                if on_hand < 30 and r.random() < 0.7:
                    recv = r.choice([50, 100, 150, 200])
                    on_hand += recv
                    movements.append([f"MOV-{store_id}-{pid}-{day.isoformat()}-recv",
                                      store_id, pid,
                                      day.isoformat(), "receipt", recv, on_hand])

    write_csv(SYSTEM, "wms_inventory_movements",
              ["movement_id", "store_id", "product_id", "movement_date", "movement_type",
               "quantity_delta", "balance_after"], movements)
    write_csv(SYSTEM, "wms_stores",
              [["store_id", "store_name", "state", "region", "opened_date"]][0],
              [[s[0], s[1], r.choice(["SP", "RJ", "MG", "RS", "PR", "BA", "SC"]),
                r.choice(["southeast", "south", "northeast", "central"]),
                (w.min_date - timedelta(days=r.randint(200, 2000))).isoformat()]
               for s in stores])
