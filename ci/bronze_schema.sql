-- Bronze SCHEMA ONLY (no rows) for CI: `dbt build` runs every model, contract and test
-- against empty sources. Regenerate from a built warehouse with ci/dump_bronze_schema.py
-- whenever a source table's columns change. Carries no data — safe to commit.
create schema if not exists bronze;
create table bronze.ads_attribution (
    "attribution_id" VARCHAR,
    "order_id" VARCHAR,
    "campaign_id" VARCHAR,
    "attribution_model" VARCHAR,
    "attribution_weight" VARCHAR,
    "touch_date" VARCHAR,
    "state" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.ads_campaign_targets (
    "campaign_id" VARCHAR,
    "target_state" VARCHAR,
    "planned_share" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.ads_campaigns (
    "campaign_id" VARCHAR,
    "campaign_name" VARCHAR,
    "objective" VARCHAR,
    "channel" VARCHAR,
    "product_category" VARCHAR,
    "start_date" VARCHAR,
    "end_date" VARCHAR,
    "budget_brl" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.ads_daily_stats (
    "spend_id" VARCHAR,
    "campaign_id" VARCHAR,
    "channel" VARCHAR,
    "product_category" VARCHAR,
    "state" VARCHAR,
    "spend_date" VARCHAR,
    "spend_brl" VARCHAR,
    "impressions" VARCHAR,
    "clicks" VARCHAR,
    "conversions" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.config_anomaly_thresholds (
    "metric_name" VARCHAR,
    "grain" VARCHAR,
    "method" VARCHAR,
    "threshold_value" VARCHAR,
    "severity" VARCHAR,
    "owner" VARCHAR,
    "effective_from" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.config_checkup_rules (
    "metric_name" VARCHAR,
    "limit_value" VARCHAR,
    "severity" VARCHAR,
    "owner" VARCHAR,
    "effective_from" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.config_inventory_policy (
    "store_id" VARCHAR,
    "abc_class" VARCHAR,
    "service_level" VARCHAR,
    "safety_stock_method" VARCHAR,
    "review_cadence_days" VARCHAR,
    "target_days_cover" VARCHAR,
    "effective_from" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.config_metric_definitions (
    "metric_name" VARCHAR,
    "definition" VARCHAR,
    "owner" VARCHAR,
    "version" VARCHAR,
    "effective_from" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.config_seller_sla (
    "sla_tier" VARCHAR,
    "promised_ship_days" VARCHAR,
    "target_on_time_rate" VARCHAR,
    "max_cancel_rate" VARCHAR,
    "max_return_rate" VARCHAR,
    "effective_from" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.crm_consent (
    "contact_id" VARCHAR,
    "customer_unique_id" VARCHAR,
    "email_opt_in" VARCHAR,
    "sms_opt_in" VARCHAR,
    "profiling_opt_in" VARCHAR,
    "consent_date" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.crm_contacts (
    "contact_id" VARCHAR,
    "customer_unique_id" VARCHAR,
    "state" VARCHAR,
    "city" VARCHAR,
    "zip_code_prefix" VARCHAR,
    "lifecycle_stage" VARCHAR,
    "acquisition_source" VARCHAR,
    "first_seen_date" VARCHAR,
    "last_seen_date" VARCHAR,
    "orders_to_date" VARCHAR,
    "value_to_date" VARCHAR,
    "loyalty_tier" VARCHAR,
    "created_date" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.crm_loyalty (
    "contact_id" VARCHAR,
    "customer_unique_id" VARCHAR,
    "tier" VARCHAR,
    "points_earned" VARCHAR,
    "points_redeemed" VARCHAR,
    "membership_status" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.ecom_order_lines (
    "order_id" VARCHAR,
    "order_item_id" VARCHAR,
    "product_id" VARCHAR,
    "category" VARCHAR,
    "quantity" VARCHAR,
    "list_price" VARCHAR,
    "net_unit_price" VARCHAR,
    "discount_amount" VARCHAR,
    "discount_pct" VARCHAR,
    "promo_id" VARCHAR,
    "freight_value" VARCHAR,
    "order_date" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.ecom_price_list (
    "product_id" VARCHAR,
    "effective_date" VARCHAR,
    "list_price" VARCHAR,
    "currency" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.erp_product_costs (
    "product_id" VARCHAR,
    "effective_from" VARCHAR,
    "effective_to" VARCHAR,
    "unit_cost_brl" VARCHAR,
    "currency" VARCHAR,
    "supplier_id" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.erp_purchase_orders (
    "po_id" VARCHAR,
    "product_id" VARCHAR,
    "supplier_id" VARCHAR,
    "order_date" VARCHAR,
    "expected_receipt_date" VARCHAR,
    "ordered_qty" VARCHAR,
    "received_qty" VARCHAR,
    "status" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.erp_supplier_terms (
    "product_id" VARCHAR,
    "supplier_id" VARCHAR,
    "lead_time_days_mean" VARCHAR,
    "lead_time_days_stddev" VARCHAR,
    "min_order_qty" VARCHAR,
    "case_pack_qty" VARCHAR,
    "unit_cost_brl" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.erp_suppliers (
    "supplier_id" VARCHAR,
    "supplier_name" VARCHAR,
    "state" VARCHAR,
    "incoterm" VARCHAR,
    "reliability_score" VARCHAR,
    "payment_terms_days" VARCHAR,
    "freight_cost_per_kg" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.ga4_events (
    "event_date" VARCHAR,
    "event_timestamp" VARCHAR,
    "user_pseudo_id" VARCHAR,
    "event_name" VARCHAR,
    "traffic_source" VARCHAR,
    "traffic_medium" VARCHAR,
    "device_category" VARCHAR,
    "geo_state" VARCHAR,
    "order_id" VARCHAR,
    "event_value_brl" VARCHAR,
    "product_id" VARCHAR,
    "product_category" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.ga4_user_map (
    "user_pseudo_id" VARCHAR,
    "customer_unique_id" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.market_geography_monthly (
    "month_start" VARCHAR,
    "state" VARCHAR,
    "population" VARCHAR,
    "households" VARCHAR,
    "addressable_customers" VARCHAR,
    "market_sales_brl" VARCHAR,
    "competitor_density_index" VARCHAR,
    "competitor_count" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.market_logistics_cost (
    "state" VARCHAR,
    "cost_to_serve_brl" VARCHAR,
    "transit_days_from_hub" VARCHAR,
    "serviceable_coverage" VARCHAR,
    "has_hub" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.mysql_customers (
    "customer_id" VARCHAR,
    "customer_unique_id" VARCHAR,
    "customer_zip_code_prefix" VARCHAR,
    "customer_city" VARCHAR,
    "customer_state" VARCHAR,
    "created_at" TIMESTAMP,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.mysql_geolocation (
    "id" BIGINT,
    "geolocation_zip_code_prefix" VARCHAR,
    "geolocation_lat" DOUBLE,
    "geolocation_lng" DOUBLE,
    "geolocation_city" VARCHAR,
    "geolocation_state" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.mysql_order_items (
    "order_id" VARCHAR,
    "order_item_id" BIGINT,
    "product_id" VARCHAR,
    "seller_id" VARCHAR,
    "shipping_limit_date" TIMESTAMP,
    "price" DECIMAL(6,2),
    "freight_value" DECIMAL(5,2),
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.mysql_order_payments (
    "order_id" VARCHAR,
    "payment_sequential" BIGINT,
    "payment_type" VARCHAR,
    "payment_installments" BIGINT,
    "payment_value" DECIMAL(6,2),
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.mysql_order_reviews (
    "review_id" VARCHAR,
    "order_id" VARCHAR,
    "review_score" BIGINT,
    "review_comment_title" VARCHAR,
    "review_comment_message" VARCHAR,
    "review_creation_date" TIMESTAMP,
    "review_answer_timestamp" TIMESTAMP,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.mysql_orders (
    "order_id" VARCHAR,
    "customer_id" VARCHAR,
    "order_status" VARCHAR,
    "order_purchase_timestamp" TIMESTAMP,
    "order_approved_at" TIMESTAMP,
    "order_delivered_carrier_date" TIMESTAMP,
    "order_delivered_customer_date" TIMESTAMP,
    "order_estimated_delivery_date" TIMESTAMP,
    "updated_at" TIMESTAMP,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.mysql_product_category_name_translation (
    "product_category_name" VARCHAR,
    "product_category_name_english" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.mysql_products (
    "product_id" VARCHAR,
    "product_category_name" VARCHAR,
    "product_name_lenght" BIGINT,
    "product_description_lenght" BIGINT,
    "product_photos_qty" BIGINT,
    "product_weight_g" BIGINT,
    "product_length_cm" BIGINT,
    "product_height_cm" BIGINT,
    "product_width_cm" BIGINT,
    "created_at" TIMESTAMP,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.mysql_sellers (
    "seller_id" VARCHAR,
    "seller_zip_code_prefix" VARCHAR,
    "seller_city" VARCHAR,
    "seller_state" VARCHAR,
    "created_at" TIMESTAMP,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.pricing_promotion_exposures (
    "promo_id" VARCHAR,
    "target_category" VARCHAR,
    "arm" VARCHAR,
    "window_start" VARCHAR,
    "window_end" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.pricing_promotions (
    "promo_id" VARCHAR,
    "target_category" VARCHAR,
    "mechanic" VARCHAR,
    "start_date" VARCHAR,
    "end_date" VARCHAR,
    "duration_days" VARCHAR,
    "discount_pct" VARCHAR,
    "budget_brl" VARCHAR,
    "design_grade" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.support_csat (
    "csat_id" VARCHAR,
    "order_id" VARCHAR,
    "csat_score" VARCHAR,
    "days_late" VARCHAR,
    "survey_date" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.support_refunds (
    "refund_id" VARCHAR,
    "return_id" VARCHAR,
    "order_id" VARCHAR,
    "refund_amount_brl" VARCHAR,
    "status" VARCHAR,
    "reason" VARCHAR,
    "refund_date" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.support_returns (
    "return_id" VARCHAR,
    "order_id" VARCHAR,
    "product_id" VARCHAR,
    "reason" VARCHAR,
    "quantity" VARCHAR,
    "requested_date" VARCHAR,
    "received_date" VARCHAR,
    "refund_amount_brl" VARCHAR,
    "status" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.support_tickets (
    "ticket_id" VARCHAR,
    "order_id" VARCHAR,
    "topic" VARCHAR,
    "channel" VARCHAR,
    "opened_date" VARCHAR,
    "closed_date" VARCHAR,
    "status" VARCHAR,
    "first_response_hours" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.wms_carriers (
    "carrier_id" VARCHAR,
    "carrier_name" VARCHAR,
    "base_on_time_rate" VARCHAR,
    "promised_days" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.wms_inventory_movements (
    "movement_id" VARCHAR,
    "store_id" VARCHAR,
    "product_id" VARCHAR,
    "movement_date" VARCHAR,
    "movement_type" VARCHAR,
    "quantity_delta" VARCHAR,
    "balance_after" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.wms_shipment_events (
    "event_id" VARCHAR,
    "shipment_id" VARCHAR,
    "order_id" VARCHAR,
    "event_type" VARCHAR,
    "event_ts" VARCHAR,
    "state" VARCHAR,
    "carrier_id" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.wms_shipments (
    "shipment_id" VARCHAR,
    "order_id" VARCHAR,
    "carrier_id" VARCHAR,
    "destination_state" VARCHAR,
    "order_ts" VARCHAR,
    "shipped_ts" VARCHAR,
    "promised_ts" VARCHAR,
    "delivered_ts" VARCHAR,
    "days_late" VARCHAR,
    "is_late" VARCHAR,
    "status" VARCHAR,
    "delay_code" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
create table bronze.wms_stores (
    "store_id" VARCHAR,
    "store_name" VARCHAR,
    "state" VARCHAR,
    "region" VARCHAR,
    "opened_date" VARCHAR,
    "_loaded_at" TIMESTAMP WITH TIME ZONE,
    "_source_system" VARCHAR,
    "ingested_on" DATE,
    "run" VARCHAR,
    "ingestion_date" DATE
);
