"""Registry of the source SYSTEMS the platform ingests.

Each entry mirrors a real-world system (CRM, GA4, ad platform, ERP, WMS, support desk,
pricing engine, market panel, business config). Files land under
`data-sources/<system>/<table>.csv` and are landed to the lake as
`s3://bronze/<system>/<table>/ingested_on=.../run=.../part-0.parquet`.

`restatement_days` records how far back a system revises already-delivered data. GA4 and the
ad platforms restate for weeks; ignoring that permanently understates recent spend, which is
the single most common way an ads pipeline silently lies.
"""
from __future__ import annotations

# system -> {table: {"pk": [...], "restatement_days": int}}
SOURCE_SYSTEMS: dict[str, dict[str, dict]] = {
    "crm": {
        "crm_contacts":  {"pk": ["contact_id"], "restatement_days": 1},
        "crm_loyalty":   {"pk": ["contact_id"], "restatement_days": 1},
        "crm_consent":   {"pk": ["contact_id"], "restatement_days": 1},
    },
    "ads": {
        "ads_campaigns":        {"pk": ["campaign_id"], "restatement_days": 1},
        "ads_campaign_targets": {"pk": ["campaign_id", "target_state"], "restatement_days": 1},
        # Ad platforms revise conversions/spend for weeks after the fact.
        "ads_daily_stats":      {"pk": ["spend_id"], "restatement_days": 28},
        "ads_attribution":      {"pk": ["attribution_id"], "restatement_days": 28},
    },
    "ecom": {
        "ecom_order_lines": {"pk": ["order_id", "order_item_id"], "restatement_days": 3},
        "ecom_price_list":  {"pk": ["product_id", "effective_date"], "restatement_days": 1},
    },
    "erp": {
        "erp_suppliers":       {"pk": ["supplier_id"], "restatement_days": 1},
        "erp_supplier_terms":  {"pk": ["product_id", "supplier_id"], "restatement_days": 1},
        "erp_product_costs":   {"pk": ["product_id", "effective_from"], "restatement_days": 1},
        "erp_purchase_orders": {"pk": ["po_id"], "restatement_days": 7},
    },
    "wms": {
        "wms_carriers":            {"pk": ["carrier_id"], "restatement_days": 1},
        "wms_stores":              {"pk": ["store_id"], "restatement_days": 1},
        "wms_shipments":           {"pk": ["shipment_id"], "restatement_days": 7},
        "wms_shipment_events":     {"pk": ["event_id"], "restatement_days": 7},
        "wms_inventory_movements": {"pk": ["movement_id"], "restatement_days": 3},
    },
    "support": {
        "support_returns": {"pk": ["return_id"], "restatement_days": 14},
        "support_refunds": {"pk": ["refund_id"], "restatement_days": 14},
        "support_csat":    {"pk": ["csat_id"], "restatement_days": 14},
        "support_tickets": {"pk": ["ticket_id"], "restatement_days": 14},
    },
    "pricing": {
        "promotions":          {"pk": ["promo_id"], "restatement_days": 1},
        "promotion_exposures": {"pk": ["promo_id", "arm"], "restatement_days": 1},
    },
    "ga4": {
        # GA4's BigQuery export restates the last 3 days.
        "ga4_events":   {"pk": ["event_timestamp", "user_pseudo_id", "event_name"],
                         "restatement_days": 3},
        "ga4_user_map": {"pk": ["user_pseudo_id"], "restatement_days": 3},
    },
    "market": {
        "market_geography_monthly": {"pk": ["month_start", "state"], "restatement_days": 1},
        "market_logistics_cost":    {"pk": ["state"], "restatement_days": 1},
    },
    "config": {
        "config_inventory_policy":   {"pk": ["store_id", "abc_class"], "restatement_days": 1},
        "config_seller_sla":         {"pk": ["sla_tier"], "restatement_days": 1},
        "config_anomaly_thresholds": {"pk": ["metric_name", "grain"], "restatement_days": 1},
        "config_checkup_rules":      {"pk": ["metric_name"], "restatement_days": 1},
        "config_metric_definitions": {"pk": ["metric_name"], "restatement_days": 1},
    },
}


def all_tables() -> list[tuple[str, str, dict]]:
    """Flatten to (system, table, meta)."""
    return [(s, t, m) for s, tables in SOURCE_SYSTEMS.items() for t, m in tables.items()]
