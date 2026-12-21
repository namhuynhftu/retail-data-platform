"""Business configuration source — owned by the business, versioned as data.

These are POLICY, not observations: service levels, SLA targets, anomaly thresholds and
metric-owner assignments. They live as a source so that a threshold change is a data change
with a date on it, not a code deploy — and so the agent can cite which policy version an
alert was raised under.
"""
from __future__ import annotations

from ._world import World, rng, write_csv

SYSTEM = "config"

SERVICE_LEVELS = [("A", 0.98, "normal_approx"), ("B", 0.95, "normal_approx"),
                  ("C", 0.90, "simple_cover")]

# Operating limits for the business checkup's LEVEL rule, in the semantic layer's metric
# vocabulary ("repeat_customer_rate" — NOT fact_metric_daily's "on_time_rate"), so the
# checkup registry maps straight onto them. Values/severities mirror the v1 declared
# defaults exactly: this change ratifies their provenance, it does not re-set them.
CHECKUP_RULES = [
    # metric_name, limit_value, severity, owner
    ("repeat_customer_rate", 0.25, "high", "crm_owner"),
    ("stockout_risk_rate", 0.15, "high", "supply_owner"),
]

ANOMALY_METRICS = [
    ("net_revenue", "day", "zscore", 3.0, "critical", "revenue_owner"),
    ("order_count", "day", "zscore", 3.0, "high", "revenue_owner"),
    ("cancel_rate", "day", "threshold", 0.06, "high", "ops_owner"),
    ("return_rate", "week", "threshold", 0.09, "high", "cx_owner"),
    ("on_time_rate", "week", "threshold", 0.85, "critical", "ops_owner"),
    ("avg_csat", "week", "threshold", 3.8, "high", "cx_owner"),
    ("ad_spend", "day", "zscore", 3.5, "medium", "marketing_owner"),
    ("roas", "week", "threshold", 2.0, "high", "marketing_owner"),
    ("stockout_sku_count", "day", "zscore", 3.0, "medium", "supply_owner"),
    ("gross_margin_pct", "week", "threshold", 0.18, "critical", "finance_owner"),
]


def generate(w: World) -> None:
    r = rng("config")

    # Inventory policy per store/product class — ABC by velocity is assigned in dbt;
    # here we publish the policy each class must obey.
    policy = []
    for store_i in range(1, 16):
        for cls, sl, method in SERVICE_LEVELS:
            policy.append([f"STORE-{store_i:02d}", cls, sl, method,
                           r.choice([7, 14, 21]),          # review cadence days
                           r.choice([7, 10, 14, 21, 30]),  # target days of cover
                           w.min_date.isoformat()])

    write_csv(SYSTEM, "config_inventory_policy",
              ["store_id", "abc_class", "service_level", "safety_stock_method",
               "review_cadence_days", "target_days_cover", "effective_from"], policy)

    write_csv(SYSTEM, "config_seller_sla",
              ["sla_tier", "promised_ship_days", "target_on_time_rate",
               "max_cancel_rate", "max_return_rate", "effective_from"],
              [["premium", 2, 0.95, 0.02, 0.05, w.min_date.isoformat()],
               ["standard", 4, 0.88, 0.04, 0.08, w.min_date.isoformat()],
               ["basic", 7, 0.80, 0.06, 0.12, w.min_date.isoformat()]])

    write_csv(SYSTEM, "config_anomaly_thresholds",
              ["metric_name", "grain", "method", "threshold_value", "severity",
               "owner", "effective_from"],
              [[m, g, meth, t, sev, own, w.min_date.isoformat()]
               for m, g, meth, t, sev, own in ANOMALY_METRICS])

    write_csv(SYSTEM, "config_checkup_rules",
              ["metric_name", "limit_value", "severity", "owner", "effective_from"],
              [[m, lim, sev, own, w.min_date.isoformat()]
               for m, lim, sev, own in CHECKUP_RULES])

    write_csv(SYSTEM, "config_metric_definitions",
              ["metric_name", "definition", "owner", "version", "effective_from"],
              [["net_revenue", ("Item revenue excl. freight, delivered+shipped statuses, "
                "less refunds"), "finance_owner", "v1", w.min_date.isoformat()],
               ["gross_merchandise_value", "Item revenue excl. freight, all statuses",
                "finance_owner", "v1", w.min_date.isoformat()],
               ["repeat_customer_rate", "Share of PEOPLE with 2+ completed orders",
                "crm_owner", "v1", w.min_date.isoformat()],
               ["roas", "Attributed revenue / ad spend, campaign-day grain",
                "marketing_owner", "v1", w.min_date.isoformat()],
               ["on_time_rate", "Delivered on or before promised date / delivered orders",
                "ops_owner", "v1", w.min_date.isoformat()]])
