CREATE SCHEMA IF NOT EXISTS analytics;

CREATE TABLE IF NOT EXISTS analytics.etl_batches (
    batch_id       VARCHAR(64) PRIMARY KEY,
    loaded_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    currency_code  CHAR(3) NOT NULL DEFAULT 'USD',
    row_summary    JSONB NOT NULL DEFAULT '{}'::JSONB
);

CREATE TABLE IF NOT EXISTS analytics.dim_products (
    sku_id               VARCHAR(32) PRIMARY KEY,
    product_name         VARCHAR(150) NOT NULL,
    category             VARCHAR(64) NOT NULL,
    mrp_usd              NUMERIC(12, 2) NOT NULL CHECK (mrp_usd > 0),
    landed_cogs_usd      NUMERIC(12, 2) NOT NULL CHECK (landed_cogs_usd >= 0),
    weight_tier          VARCHAR(16) NOT NULL CHECK (weight_tier IN ('Light', 'Medium', 'Heavy')),
    restockable_pct      NUMERIC(5, 4) NOT NULL CHECK (restockable_pct BETWEEN 0 AND 1),
    is_active            BOOLEAN NOT NULL DEFAULT TRUE,
    batch_id             VARCHAR(64) NOT NULL REFERENCES analytics.etl_batches(batch_id)
);

CREATE TABLE IF NOT EXISTS analytics.fact_orders (
    order_id             VARCHAR(32) PRIMARY KEY,
    order_date           DATE NOT NULL,
    channel              VARCHAR(32) NOT NULL,
    payment_mode         VARCHAR(16) NOT NULL CHECK (payment_mode IN ('Prepaid', 'COD')),
    shipping_zone        VARCHAR(16) NOT NULL CHECK (shipping_zone IN ('Zone_A', 'Zone_B', 'Zone_C', 'Zone_D', 'Zone_E')),
    promo_code           VARCHAR(32),
    gross_order_usd      NUMERIC(12, 2) NOT NULL CHECK (gross_order_usd >= 0),
    order_discount_usd   NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (order_discount_usd >= 0),
    gateway_fee_usd      NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (gateway_fee_usd >= 0),
    cod_handling_fee_usd NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (cod_handling_fee_usd >= 0),
    forward_shipping_usd NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (forward_shipping_usd >= 0),
    order_status         VARCHAR(24) NOT NULL CHECK (order_status IN ('Delivered', 'Returned', 'RTO')),
    batch_id             VARCHAR(64) NOT NULL REFERENCES analytics.etl_batches(batch_id)
);

CREATE TABLE IF NOT EXISTS analytics.fact_order_items (
    order_item_id        VARCHAR(40) PRIMARY KEY,
    order_id             VARCHAR(32) NOT NULL REFERENCES analytics.fact_orders(order_id) ON DELETE CASCADE,
    sku_id               VARCHAR(32) NOT NULL REFERENCES analytics.dim_products(sku_id),
    quantity             INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_usd       NUMERIC(12, 2) NOT NULL CHECK (unit_price_usd >= 0),
    line_discount_usd    NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (line_discount_usd >= 0),
    line_cogs_usd        NUMERIC(12, 2) NOT NULL CHECK (line_cogs_usd >= 0),
    batch_id             VARCHAR(64) NOT NULL REFERENCES analytics.etl_batches(batch_id)
);

CREATE TABLE IF NOT EXISTS analytics.fact_returns (
    return_id            VARCHAR(40) PRIMARY KEY,
    order_id             VARCHAR(32) NOT NULL REFERENCES analytics.fact_orders(order_id) ON DELETE CASCADE,
    order_item_id        VARCHAR(40) NOT NULL REFERENCES analytics.fact_order_items(order_item_id) ON DELETE CASCADE,
    sku_id               VARCHAR(32) NOT NULL REFERENCES analytics.dim_products(sku_id),
    return_date          DATE NOT NULL,
    return_type          VARCHAR(24) NOT NULL CHECK (return_type IN ('Customer_Return', 'RTO')),
    return_reason        VARCHAR(32) NOT NULL CHECK (return_reason IN ('Size_Fit', 'Damaged', 'RTO_Refused', 'Changed_Mind')),
    returned_qty         INTEGER NOT NULL CHECK (returned_qty > 0),
    refund_amount_usd    NUMERIC(12, 2) NOT NULL CHECK (refund_amount_usd >= 0),
    reverse_shipping_usd NUMERIC(12, 2) NOT NULL CHECK (reverse_shipping_usd >= 0),
    writeoff_loss_usd    NUMERIC(12, 2) NOT NULL CHECK (writeoff_loss_usd >= 0),
    batch_id             VARCHAR(64) NOT NULL REFERENCES analytics.etl_batches(batch_id)
);

CREATE TABLE IF NOT EXISTS analytics.fact_ad_spend (
    spend_id             VARCHAR(48) PRIMARY KEY,
    spend_date           DATE NOT NULL,
    channel              VARCHAR(32) NOT NULL,
    category             VARCHAR(64) NOT NULL,
    ad_spend_usd         NUMERIC(12, 2) NOT NULL CHECK (ad_spend_usd >= 0),
    impressions          INTEGER NOT NULL DEFAULT 0 CHECK (impressions >= 0),
    clicks               INTEGER NOT NULL DEFAULT 0 CHECK (clicks >= 0),
    batch_id             VARCHAR(64) NOT NULL REFERENCES analytics.etl_batches(batch_id)
);

CREATE INDEX IF NOT EXISTS idx_fact_orders_date_channel
    ON analytics.fact_orders (order_date, channel, payment_mode, shipping_zone);

CREATE INDEX IF NOT EXISTS idx_fact_order_items_sku
    ON analytics.fact_order_items (sku_id, order_id);

CREATE INDEX IF NOT EXISTS idx_fact_returns_sku_type
    ON analytics.fact_returns (sku_id, return_type, return_reason);

CREATE INDEX IF NOT EXISTS idx_fact_ad_spend_date_channel
    ON analytics.fact_ad_spend (spend_date, channel, category);
