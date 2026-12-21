"""ERP source (stands in for NetSuite / SAP Business One).

Supplies the planning and costing master data the platform had no source for:
  - EFFECTIVE-DATED product costs (the old data had one cost applied to five years of
    history, which made every historical margin number wrong),
  - suppliers and per-product supplier terms: lead time mean/stddev, MOQ, case pack,
  - purchase orders.
"""
from __future__ import annotations

import hashlib
from datetime import date, timedelta

from ._world import BR_STATES, World, rng, write_csv

SYSTEM = "erp"

INCOTERMS = ["DAP", "EXW", "FCA"]
N_SUPPLIERS = 90


def generate(w: World) -> None:
    r = rng("erp")

    # Median realised price per product anchors a believable unit cost.
    price_of: dict[str, list[float]] = {}
    for it in w.items:
        price_of.setdefault(it["product_id"], []).append(float(it["price"]))

    suppliers = []
    for i in range(N_SUPPLIERS):
        sid = f"SUP-{i + 1:04d}"
        # Reliability drives lead-time variance, which drives safety stock in UC04/UC05.
        reliability = round(r.uniform(0.72, 0.99), 3)
        suppliers.append([sid, f"Supplier {i + 1:03d}", r.choice(BR_STATES),
                          r.choice(INCOTERMS), reliability,
                          r.choice([7, 14, 21, 30]), round(r.uniform(0.5, 4.0), 2)])

    terms, costs = [], []
    # Cost periods anchored to CALENDAR YEARS, not to fractions of the data span. Span-based
    # boundaries move every time the window grows, so each regeneration minted a fresh set of
    # effective_from dates; deduping on (product_id, effective_from) then kept all of them and
    # the as-of join saw overlapping ranges.
    span_days = (w.max_date - w.min_date).days
    period_starts = [date(y, 1, 1) for y in range(w.min_date.year, w.max_date.year + 1)]
    period_starts[0] = w.min_date

    for prod in w.products:
        pid = prod["product_id"]
        prices = sorted(price_of.get(pid, []))
        base_price = prices[len(prices) // 2] if prices else r.uniform(30, 300)
        # Derived from the product id, not drawn at random: a random supplier per run
        # meant a re-run added a second (product, supplier) row and fanned dim_product.
        sup = f"SUP-{int(hashlib.md5(pid.encode()).hexdigest()[:8], 16) % N_SUPPLIERS + 1:04d}"
        lead_mean = r.choice([3, 5, 7, 10, 14, 21, 30])
        terms.append([pid, sup, lead_mean, round(lead_mean * r.uniform(0.12, 0.45), 2),
                      r.choice([1, 5, 10, 20, 50]), r.choice([1, 6, 12, 24]),
                      round(base_price * r.uniform(0.45, 0.7), 2)])

        # Cost drifts upward over time (inflation), so as-of joins actually matter.
        cost = base_price * r.uniform(0.42, 0.68)
        for k, start in enumerate(period_starts):
            cost *= (1.0 if k == 0 else r.uniform(1.01, 1.09))
            end = (period_starts[k + 1] - timedelta(days=1)) if k + 1 < len(period_starts) else None
            costs.append([pid, start.isoformat(), end.isoformat() if end else "",
                          round(cost, 2), "BRL", sup])

    write_csv(SYSTEM, "erp_suppliers",
              ["supplier_id", "supplier_name", "state", "incoterm", "reliability_score",
               "payment_terms_days", "freight_cost_per_kg"], suppliers)
    write_csv(SYSTEM, "erp_supplier_terms",
              ["product_id", "supplier_id", "lead_time_days_mean", "lead_time_days_stddev",
               "min_order_qty", "case_pack_qty", "unit_cost_brl"], terms)
    write_csv(SYSTEM, "erp_product_costs",
              ["product_id", "effective_from", "effective_to", "unit_cost_brl",
               "currency", "supplier_id"], costs)

    # Purchase orders against the busiest products, so UC04/UC05 have real inbound supply.
    top = sorted(price_of, key=lambda p: -len(price_of[p]))[:1200]
    pos = []
    for i, pid in enumerate(top):
        for _ in range(r.randint(1, 4)):
            ordered = r.choice([20, 50, 100, 200, 500])
            od = w.min_date + timedelta(days=r.randint(0, max(1, span_days)))
            lead = r.randint(3, 30)
            recv = od + timedelta(days=lead + r.randint(-2, 6))
            received = ordered if r.random() < 0.88 else int(ordered * r.uniform(0.5, 0.95))
            pos.append([f"PO-{pid}-{od.isoformat()}", pid,
                        f"SUP-{(i % N_SUPPLIERS) + 1:04d}", od.isoformat(),
                        recv.isoformat(), ordered, received,
                        "received" if recv <= w.max_date else "open"])

    write_csv(SYSTEM, "erp_purchase_orders",
              ["po_id", "product_id", "supplier_id", "order_date", "expected_receipt_date",
               "ordered_qty", "received_qty", "status"], pos)
