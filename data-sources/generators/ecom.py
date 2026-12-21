"""Ecommerce platform source (stands in for Shopify / Magento order line detail).

The operational DB carries only the realised `price`. This source adds the fields the
evaluation flagged as fatal for UC12 and UC08:

    list_price  -> what the item would have sold for undiscounted
    discount_amount / discount_pct / promo_id
    quantity
    net_item_revenue (excl. freight)

Reconciliation invariant enforced here and tested in dbt:
    net_item_revenue = list_price * quantity - discount_amount = realised price
So the price waterfall closes exactly, and margin can finally exclude freight.
"""
from __future__ import annotations

from datetime import date

from ._world import World, rng, write_csv

SYSTEM = "ecom"


def generate(w: World) -> None:
    rng("ecom")
    promos = getattr(w, "promos", [])

    # (category -> list of (start, end, depth, promo_id)) for fast lookup per line.
    by_cat: dict[str, list[tuple[date, date, float, str]]] = {}
    for pid, cat, _m, s, e, _d, depth, _b, _g in promos:
        by_cat.setdefault(cat, []).append(
            (date.fromisoformat(s), date.fromisoformat(e), float(depth), pid))

    lines, price_list = [], []
    seen_price: dict[str, list[float]] = {}

    for it in w.items:
        o = w.order_by_id.get(it["order_id"])
        if not o or not o["order_purchase_timestamp"]:
            continue
        d = o["order_purchase_timestamp"].date()
        cat = (w.prod_by_id.get(it["product_id"]) or {}).get("category") or "unknown"
        realised = float(it["price"])
        quantity = 1  # Olist grain is one row per unit; kept explicit for the semantic layer.

        promo_id, depth = "", 0.0
        for s, e, dep, pid in by_cat.get(cat, ()):
            if s <= d <= e:
                promo_id, depth = pid, dep
                break

        # The realised price IS the discounted price, so list price is derived upward.
        # This keeps the waterfall exactly reconcilable instead of inventing a new price.
        list_price = round(realised / (1 - depth), 2) if depth else realised
        discount_amount = round(list_price * quantity - realised, 2)

        lines.append([
            it["order_id"], it["order_item_id"], it["product_id"], cat, quantity,
            round(list_price, 2), round(realised, 2), discount_amount,
            round(depth, 4), promo_id, round(float(it["freight_value"]), 2),
            d.isoformat(),
        ])
        seen_price.setdefault(it["product_id"], []).append(list_price)

    # Price list: the modal list price per product, as a pricing system would publish it.
    for pid, prices in seen_price.items():
        prices.sort()
        price_list.append([pid, w.min_date.isoformat(),
                           round(prices[len(prices) // 2], 2), "BRL"])

    write_csv(SYSTEM, "ecom_order_lines",
              ["order_id", "order_item_id", "product_id", "category", "quantity",
               "list_price", "net_unit_price", "discount_amount", "discount_pct",
               "promo_id", "freight_value", "order_date"], lines)
    write_csv(SYSTEM, "ecom_price_list",
              ["product_id", "effective_date", "list_price", "currency"], price_list)
