"""
One-time historical loader: reads raw/ CSVs → inserts into MySQL.
Run once via `make load` before first ingestion.
"""

import csv
import os
from pathlib import Path

import mysql.connector

RAW_DIR = Path(__file__).parent.parent / "raw"

DB_CONFIG = {
    "host": os.getenv("MYSQL_HOST", "localhost"),
    "port": int(os.getenv("MYSQL_PORT", "3306")),
    "user": os.getenv("MYSQL_USER", "admin"),
    "password": os.getenv("MYSQL_PASSWORD", "admin"),
    "database": os.getenv("MYSQL_DATABASE", "retail"),
    "allow_local_infile": True,
}

TABLES = [
    ("product_category_name_translation.csv", "product_category_name_translation",
     ["product_category_name", "product_category_name_english"]),
    ("olist_geolocation_dataset.csv", "geolocation",
     ["geolocation_zip_code_prefix", "geolocation_lat", "geolocation_lng",
      "geolocation_city", "geolocation_state"]),
    ("olist_sellers_dataset.csv", "sellers",
     ["seller_id", "seller_zip_code_prefix", "seller_city", "seller_state"]),
    ("olist_customers_dataset.csv", "customers",
     ["customer_id", "customer_unique_id", "customer_zip_code_prefix",
      "customer_city", "customer_state"]),
    ("olist_products_dataset.csv", "products",
     ["product_id", "product_category_name", "product_name_lenght",
      "product_description_lenght", "product_photos_qty", "product_weight_g",
      "product_length_cm", "product_height_cm", "product_width_cm"]),
    ("olist_orders_dataset.csv", "orders",
     ["order_id", "customer_id", "order_status", "order_purchase_timestamp",
      "order_approved_at", "order_delivered_carrier_date",
      "order_delivered_customer_date", "order_estimated_delivery_date"]),
    ("olist_order_items_dataset.csv", "order_items",
     ["order_id", "order_item_id", "product_id", "seller_id",
      "shipping_limit_date", "price", "freight_value"]),
    ("olist_order_payments_dataset.csv", "order_payments",
     ["order_id", "payment_sequential", "payment_type",
      "payment_installments", "payment_value"]),
    ("olist_order_reviews_dataset.csv", "order_reviews",
     ["review_id", "order_id", "review_score", "review_comment_title",
      "review_comment_message", "review_creation_date", "review_answer_timestamp"]),
]

BATCH_SIZE = 5000


def none_if_empty(val: str):
    return None if val.strip() == "" else val.strip()


def load_table(cursor, filename: str, table: str, columns: list[str]):
    filepath = RAW_DIR / filename
    if not filepath.exists():
        print(f"  [skip] {filename} not found")
        return

    placeholders = ", ".join(["%s"] * len(columns))
    col_list = ", ".join(columns)
    sql = f"INSERT IGNORE INTO {table} ({col_list}) VALUES ({placeholders})"

    batch, total = [], 0
    with open(filepath, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            batch.append(tuple(none_if_empty(row.get(c, "")) for c in columns))
            if len(batch) >= BATCH_SIZE:
                cursor.executemany(sql, batch)
                total += len(batch)
                batch = []
                print(f"  {table}: {total} rows inserted...", end="\r")
    if batch:
        cursor.executemany(sql, batch)
        total += len(batch)

    print(f"  {table}: {total} rows inserted.        ")


def main():
    print("Connecting to MySQL...")
    conn = mysql.connector.connect(**DB_CONFIG)
    conn.autocommit = False
    cursor = conn.cursor()

    for filename, table, columns in TABLES:
        print(f"Loading {table}...")
        load_table(cursor, filename, table, columns)
        conn.commit()

    cursor.close()
    conn.close()
    print("Done.")


if __name__ == "__main__":
    main()
