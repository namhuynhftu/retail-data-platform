"""CRM source (stands in for Salesforce / HubSpot).

Delivers the person-level identity, lifecycle stage, loyalty tier and marketing consent
that the operational DB does not carry. Person grain is `customer_unique_id` — this is the
source that makes person-grain analytics (UC03) possible at all.
"""
from __future__ import annotations

from datetime import timedelta

from ._world import World, rng, write_csv

SYSTEM = "crm"

LIFECYCLE = ["lead", "first_time_buyer", "active", "lapsing", "churned", "reactivated"]
TIERS = [("bronze", 0), ("silver", 1500), ("gold", 5000), ("platinum", 15000)]
ACQ_SOURCES = ["paid_search", "paid_social", "organic", "referral", "email", "marketplace"]


def _tier(ltv: float) -> str:
    tier = "bronze"
    for name, floor in TIERS:
        if ltv >= floor:
            tier = name
    return tier


def generate(w: World) -> None:
    r = rng("crm")

    # Aggregate orders to the person, so lifecycle is a fact about behaviour, not a coin flip.
    by_person: dict[str, dict] = {}
    for o in w.orders:
        c = w.cust_by_id.get(o["customer_id"])
        if not c or not o["order_purchase_timestamp"]:
            continue
        p = by_person.setdefault(c["customer_unique_id"], {
            "state": c["customer_state"], "city": c["customer_city"],
            "zip": c["customer_zip_code_prefix"], "orders": 0, "value": 0.0,
            "first": o["order_purchase_timestamp"], "last": o["order_purchase_timestamp"],
        })
        p["orders"] += 1
        p["value"] += w.order_value(o["order_id"])
        p["first"] = min(p["first"], o["order_purchase_timestamp"])
        p["last"] = max(p["last"], o["order_purchase_timestamp"])

    contacts, loyalty, consent = [], [], []
    for uid, p in sorted(by_person.items()):
        recency = (w.max_date - p["last"].date()).days
        if p["orders"] >= 2 and recency <= 90:
            stage = "active"
        elif p["orders"] >= 2 and recency <= 240:
            stage = "lapsing"
        elif p["orders"] >= 2:
            stage = "churned"
        elif recency <= 120:
            stage = "first_time_buyer"
        else:
            stage = "churned"
        if p["orders"] >= 3 and 90 < recency <= 200 and r.random() < 0.25:
            stage = "reactivated"

        tier = _tier(p["value"])
        contacts.append([
            f"CRM-{uid[:16]}", uid, p["state"], p["city"], p["zip"], stage,
            r.choice(ACQ_SOURCES), p["first"].date().isoformat(), p["last"].date().isoformat(),
            p["orders"], round(p["value"], 2), tier,
            (p["first"] - timedelta(days=r.randint(0, 45))).date().isoformat(),
        ])
        # Points accrue with spend; redemption is a fraction of what was earned.
        earned = int(p["value"] / 10)
        loyalty.append([f"CRM-{uid[:16]}", uid, tier, earned,
                        int(earned * r.uniform(0.0, 0.6)),
                        "active" if stage in ("active", "reactivated") else "dormant"])
        consent.append([f"CRM-{uid[:16]}", uid,
                        int(r.random() < 0.72), int(r.random() < 0.55),
                        int(r.random() < 0.31), p["first"].date().isoformat()])

    write_csv(SYSTEM, "crm_contacts",
              ["contact_id", "customer_unique_id", "state", "city", "zip_code_prefix",
               "lifecycle_stage", "acquisition_source", "first_seen_date", "last_seen_date",
               "orders_to_date", "value_to_date", "loyalty_tier", "created_date"],
              contacts)
    write_csv(SYSTEM, "crm_loyalty",
              ["contact_id", "customer_unique_id", "tier", "points_earned",
               "points_redeemed", "membership_status"],
              loyalty)
    write_csv(SYSTEM, "crm_consent",
              ["contact_id", "customer_unique_id", "email_opt_in", "sms_opt_in",
               "profiling_opt_in", "consent_date"],
              consent)
