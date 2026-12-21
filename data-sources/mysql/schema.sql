-- Retail e-commerce schema (Olist Brazilian E-Commerce dataset)
-- Table names strip olist_ prefix and _dataset suffix from CSV filenames

CREATE DATABASE IF NOT EXISTS retail;
USE retail;

CREATE TABLE IF NOT EXISTS customers (
    customer_id           VARCHAR(64)  NOT NULL PRIMARY KEY,
    customer_unique_id    VARCHAR(64)  NOT NULL,
    customer_zip_code_prefix VARCHAR(10),
    customer_city         VARCHAR(100),
    customer_state        CHAR(2),
    created_at            TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS geolocation (
    id                          BIGINT       NOT NULL AUTO_INCREMENT PRIMARY KEY,
    geolocation_zip_code_prefix VARCHAR(10),
    geolocation_lat             DOUBLE,
    geolocation_lng             DOUBLE,
    geolocation_city            VARCHAR(100),
    geolocation_state           CHAR(2),
    INDEX idx_zip (geolocation_zip_code_prefix)
);

CREATE TABLE IF NOT EXISTS sellers (
    seller_id                VARCHAR(64)  NOT NULL PRIMARY KEY,
    seller_zip_code_prefix   VARCHAR(10),
    seller_city              VARCHAR(100),
    seller_state             CHAR(2),
    created_at               TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS product_category_name_translation (
    product_category_name         VARCHAR(100) NOT NULL PRIMARY KEY,
    product_category_name_english VARCHAR(100)
);

CREATE TABLE IF NOT EXISTS products (
    product_id                   VARCHAR(64)  NOT NULL PRIMARY KEY,
    product_category_name        VARCHAR(100),
    product_name_lenght          INT,
    product_description_lenght   INT,
    product_photos_qty           INT,
    product_weight_g             INT,
    product_length_cm            INT,
    product_height_cm            INT,
    product_width_cm             INT,
    created_at                   TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS orders (
    order_id                      VARCHAR(64)  NOT NULL PRIMARY KEY,
    customer_id                   VARCHAR(64)  NOT NULL,
    order_status                  VARCHAR(30),
    order_purchase_timestamp      DATETIME,
    order_approved_at             DATETIME,
    order_delivered_carrier_date  DATETIME,
    order_delivered_customer_date DATETIME,
    order_estimated_delivery_date DATETIME,
    updated_at                    TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_customer (customer_id),
    INDEX idx_updated (updated_at),
    INDEX idx_purchase (order_purchase_timestamp)
);

CREATE TABLE IF NOT EXISTS order_items (
    order_id             VARCHAR(64)    NOT NULL,
    order_item_id        INT            NOT NULL,
    product_id           VARCHAR(64),
    seller_id            VARCHAR(64),
    shipping_limit_date  DATETIME,
    price                DECIMAL(10, 2),
    freight_value        DECIMAL(10, 2),
    PRIMARY KEY (order_id, order_item_id),
    INDEX idx_product (product_id),
    INDEX idx_seller (seller_id)
);

CREATE TABLE IF NOT EXISTS order_payments (
    order_id              VARCHAR(64)   NOT NULL,
    payment_sequential    INT           NOT NULL,
    payment_type          VARCHAR(30),
    payment_installments  INT,
    payment_value         DECIMAL(10, 2),
    PRIMARY KEY (order_id, payment_sequential)
);

CREATE TABLE IF NOT EXISTS order_reviews (
    review_id               VARCHAR(64)  NOT NULL PRIMARY KEY,
    order_id                VARCHAR(64)  NOT NULL,
    review_score            TINYINT,
    review_comment_title    TEXT,
    review_comment_message  TEXT,
    review_creation_date    DATETIME,
    review_answer_timestamp DATETIME,
    INDEX idx_order (order_id)
);
