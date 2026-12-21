"""Support / returns source (stands in for Zendesk / Gorgias / Loop Returns).

This is the source that makes UC10's headline claim true. Return probability and CSAT are
computed FROM the order's actual lateness, so "late delivery hurts CX" is a real, measurable
relationship in the data rather than an assertion. The old warehouse had late and on-time
orders both averaging 4.05 stars because scores were drawn independently.

Also supplies refunds, which net revenue (UC01/UC09/UC12) needs and the platform never had.
"""
from __future__ import annotations

from datetime import timedelta

from ._world import World, rng, write_csv

SYSTEM = "support"

RETURN_REASONS = ["damaged", "not_as_described", "late_arrival", "changed_mind",
                  "wrong_item", "quality"]
TICKET_TOPICS = ["where_is_my_order", "return_request", "product_question",
                 "billing", "complaint"]
CHANNELS = ["email", "chat", "phone"]


def generate(w: World) -> None:
    r = rng("support")

    returns, refunds, tickets, csat = [], [], [], []

    for o in w.orders:
        late = w.days_late(o)
        delivered = o["order_delivered_customer_date"]
        if not delivered:
            continue
        order_value = w.order_value(o["order_id"])
        lateness = max(0.0, late or 0.0)

        # ── CAUSAL LINK: lateness raises return probability ──────────────────────
        p_return = 0.035 + min(0.22, lateness * 0.012)
        if r.random() < p_return:
            reason = "late_arrival" if lateness > 3 and r.random() < 0.55 \
                else r.choice(RETURN_REASONS)
            req = delivered + timedelta(days=r.randint(1, 21))
            recv = req + timedelta(days=r.randint(2, 12))
            items = w.items_by_order.get(o["order_id"], [])
            it = r.choice(items) if items else None
            qty = 1
            amount = round(float(it["price"]) if it else order_value * 0.6, 2)
            rid = f"RET-{o['order_id']}"
            returns.append([rid, o["order_id"],
                            it["product_id"] if it else "", reason, qty,
                            req.date().isoformat(), recv.date().isoformat(),
                            amount, "received"])
            refunds.append([f"REF-{o['order_id']}", rid, o["order_id"],
                            amount, "refunded", reason,
                            (recv + timedelta(days=r.randint(1, 5))).date().isoformat()])

        # ── CAUSAL LINK: lateness lowers CSAT ────────────────────────────────────
        base = 4.75
        score = base - min(3.2, lateness * 0.28) - r.uniform(0, 0.55)
        score = max(1, min(5, round(score)))
        csat.append([f"CSAT-{o['order_id']}", o["order_id"],
                     score, round(lateness, 2),
                     (delivered + timedelta(days=r.randint(1, 10))).date().isoformat()])

        # Tickets: mostly WISMO, and WISMO tracks lateness too.
        p_ticket = 0.04 + min(0.30, lateness * 0.018)
        if r.random() < p_ticket:
            topic = "where_is_my_order" if lateness > 1 and r.random() < 0.6 \
                else r.choice(TICKET_TOPICS)
            opened = delivered - timedelta(days=r.randint(0, 5))
            tickets.append([f"TCK-{o['order_id']}", o["order_id"], topic,
                            r.choice(CHANNELS), opened.date().isoformat(),
                            (opened + timedelta(days=r.randint(0, 6))).date().isoformat(),
                            r.choice(["resolved", "resolved", "resolved", "escalated"]),
                            round(r.uniform(0.2, 48.0), 2)])

    write_csv(SYSTEM, "support_returns",
              ["return_id", "order_id", "product_id", "reason", "quantity",
               "requested_date", "received_date", "refund_amount_brl", "status"], returns)
    write_csv(SYSTEM, "support_refunds",
              ["refund_id", "return_id", "order_id", "refund_amount_brl", "status",
               "reason", "refund_date"], refunds)
    write_csv(SYSTEM, "support_csat",
              ["csat_id", "order_id", "csat_score", "days_late", "survey_date"], csat)
    write_csv(SYSTEM, "support_tickets",
              ["ticket_id", "order_id", "topic", "channel", "opened_date", "closed_date",
               "status", "first_response_hours"], tickets)
