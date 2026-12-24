CREATE OR REPLACE VIEW analytics.v_order_economics AS
WITH return_agg AS (
    SELECT
        order_id,
        COALESCE(SUM(refund_amount_usd), 0)::NUMERIC(12, 2)          AS refund_amount_usd,
        COALESCE(SUM(reverse_shipping_usd), 0)::NUMERIC(12, 2)       AS reverse_shipping_usd,
        COALESCE(SUM(writeoff_loss_usd), 0)::NUMERIC(12, 2)          AS writeoff_loss_usd,
        COALESCE(SUM(returned_qty), 0)::INTEGER                      AS returned_qty
    FROM analytics.fact_returns
    GROUP BY order_id
),
item_agg AS (
    SELECT
        order_id,
        COALESCE(SUM(quantity), 0)::INTEGER                          AS total_qty,
        COALESCE(SUM(line_cogs_usd), 0)::NUMERIC(12, 2)              AS total_cogs_usd
    FROM analytics.fact_order_items
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.batch_id,
    o.order_date,
    DATE_TRUNC('month', o.order_date)::DATE                      AS order_month,
    o.channel,
    o.payment_mode,
    o.shipping_zone,
    COALESCE(o.promo_code, 'NO_PROMO')                             AS promo_code,
    o.order_status,
    COALESCE(i.total_qty, 0)                                     AS total_qty,
    COALESCE(r.returned_qty, 0)                                  AS returned_qty,
    o.gross_order_usd,
    o.order_discount_usd,
    (o.gross_order_usd - o.order_discount_usd)::NUMERIC(12, 2)   AS net_billed_usd,
    COALESCE(r.refund_amount_usd, 0)::NUMERIC(12, 2)             AS refund_amount_usd,
    ((o.gross_order_usd - o.order_discount_usd) - COALESCE(r.refund_amount_usd, 0))::NUMERIC(12, 2) AS net_realized_revenue_usd,
    COALESCE(i.total_cogs_usd, 0)::NUMERIC(12, 2)                AS total_cogs_usd,
    o.gateway_fee_usd,
    o.cod_handling_fee_usd,
    o.forward_shipping_usd,
    COALESCE(r.reverse_shipping_usd, 0)::NUMERIC(12, 2)          AS reverse_shipping_usd,
    COALESCE(r.writeoff_loss_usd, 0)::NUMERIC(12, 2)             AS writeoff_loss_usd,
    (
        o.gateway_fee_usd
        + o.cod_handling_fee_usd
        + o.forward_shipping_usd
        + COALESCE(r.reverse_shipping_usd, 0)
        + COALESCE(r.writeoff_loss_usd, 0)
    )::NUMERIC(12, 2)                                            AS total_leakage_usd,
    (
        ((o.gross_order_usd - o.order_discount_usd) - COALESCE(r.refund_amount_usd, 0))
        - COALESCE(i.total_cogs_usd, 0)
        - o.gateway_fee_usd
        - o.cod_handling_fee_usd
        - o.forward_shipping_usd
        - COALESCE(r.reverse_shipping_usd, 0)
        - COALESCE(r.writeoff_loss_usd, 0)
    )::NUMERIC(12, 2)                                            AS contribution_margin_usd
FROM analytics.fact_orders o
LEFT JOIN item_agg i   ON i.order_id = o.order_id
LEFT JOIN return_agg r ON r.order_id = o.order_id;

CREATE OR REPLACE VIEW analytics.v_sku_quadrant_audit AS
WITH sku_items AS (
    SELECT
        sku_id,
        SUM(quantity)::INTEGER                                   AS gross_units,
        SUM(unit_price_usd * quantity)::NUMERIC(12, 2)           AS gross_merch_usd,
        SUM(line_discount_usd)::NUMERIC(12, 2)                   AS line_discount_usd,
        SUM(line_cogs_usd)::NUMERIC(12, 2)                       AS line_cogs_usd
    FROM analytics.fact_order_items
    GROUP BY sku_id
),
sku_returns AS (
    SELECT
        sku_id,
        SUM(returned_qty)::INTEGER                               AS returned_units,
        SUM(refund_amount_usd)::NUMERIC(12, 2)                   AS refund_usd,
        SUM(reverse_shipping_usd)::NUMERIC(12, 2)                AS reverse_shipping_usd,
        SUM(writeoff_loss_usd)::NUMERIC(12, 2)                   AS writeoff_loss_usd
    FROM analytics.fact_returns
    GROUP BY sku_id
)
SELECT
    p.sku_id,
    p.product_name,
    p.category,
    p.weight_tier,
    p.mrp_usd,
    p.landed_cogs_usd,
    COALESCE(si.gross_units, 0)                                  AS gross_units,
    COALESCE(sr.returned_units, 0)                               AS returned_units,
    (COALESCE(si.gross_units, 0) - COALESCE(sr.returned_units, 0)) AS net_units,
    CASE
        WHEN COALESCE(si.gross_units, 0) = 0 THEN 0
        ELSE ROUND(COALESCE(sr.returned_units, 0)::NUMERIC / si.gross_units, 4)
    END                                                          AS return_rate_pct,
    (COALESCE(si.gross_merch_usd, 0) - COALESCE(si.line_discount_usd, 0) - COALESCE(sr.refund_usd, 0))::NUMERIC(12, 2) AS net_revenue_usd,
    COALESCE(si.line_cogs_usd, 0)::NUMERIC(12, 2)                AS cogs_usd,
    (COALESCE(sr.reverse_shipping_usd, 0) + COALESCE(sr.writeoff_loss_usd, 0))::NUMERIC(12, 2) AS return_leakage_usd,
    (
        (COALESCE(si.gross_merch_usd, 0) - COALESCE(si.line_discount_usd, 0) - COALESCE(sr.refund_usd, 0))
        - COALESCE(si.line_cogs_usd, 0)
        - COALESCE(sr.reverse_shipping_usd, 0)
        - COALESCE(sr.writeoff_loss_usd, 0)
    )::NUMERIC(12, 2)                                            AS sku_contribution_usd,
    CASE
        WHEN (COALESCE(si.gross_merch_usd, 0) - COALESCE(si.line_discount_usd, 0) - COALESCE(sr.refund_usd, 0)) <= 0 THEN 0
        ELSE ROUND(
            (
                (COALESCE(si.gross_merch_usd, 0) - COALESCE(si.line_discount_usd, 0) - COALESCE(sr.refund_usd, 0))
                - COALESCE(si.line_cogs_usd, 0)
                - COALESCE(sr.reverse_shipping_usd, 0)
                - COALESCE(sr.writeoff_loss_usd, 0)
            ) / (COALESCE(si.gross_merch_usd, 0) - COALESCE(si.line_discount_usd, 0) - COALESCE(sr.refund_usd, 0)),
            4
        )
    END                                                          AS contribution_margin_pct,
    CASE
        WHEN (COALESCE(si.gross_units, 0) - COALESCE(sr.returned_units, 0)) >= 250
             AND (
                 (COALESCE(si.gross_merch_usd, 0) - COALESCE(si.line_discount_usd, 0) - COALESCE(sr.refund_usd, 0)) > 0
                 AND (
                     (COALESCE(si.gross_merch_usd, 0) - COALESCE(si.line_discount_usd, 0) - COALESCE(sr.refund_usd, 0))
                     - COALESCE(si.line_cogs_usd, 0)
                     - COALESCE(sr.reverse_shipping_usd, 0)
                     - COALESCE(sr.writeoff_loss_usd, 0)
                 ) / (COALESCE(si.gross_merch_usd, 0) - COALESCE(si.line_discount_usd, 0) - COALESCE(sr.refund_usd, 0)) >= 0.12
             ) THEN 'Star_SKU'
        WHEN (
                 (COALESCE(si.gross_merch_usd, 0) - COALESCE(si.line_discount_usd, 0) - COALESCE(sr.refund_usd, 0)) <= 0
                 OR (
                     (COALESCE(si.gross_merch_usd, 0) - COALESCE(si.line_discount_usd, 0) - COALESCE(sr.refund_usd, 0))
                     - COALESCE(si.line_cogs_usd, 0)
                     - COALESCE(sr.reverse_shipping_usd, 0)
                     - COALESCE(sr.writeoff_loss_usd, 0)
                 ) / NULLIF((COALESCE(si.gross_merch_usd, 0) - COALESCE(si.line_discount_usd, 0) - COALESCE(sr.refund_usd, 0)), 0) < 0.00
             ) THEN 'Margin_Trap'
        WHEN (COALESCE(si.gross_units, 0) - COALESCE(sr.returned_units, 0)) >= 250 THEN 'Volume_Drain'
        ELSE 'Niche_Watch'
    END                                                          AS quadrant_tag
FROM analytics.dim_products p
LEFT JOIN sku_items si   ON si.sku_id = p.sku_id
LEFT JOIN sku_returns sr ON sr.sku_id = p.sku_id;

CREATE OR REPLACE VIEW analytics.v_payment_zone_leakage AS
SELECT
    payment_mode,
    shipping_zone,
    COUNT(*)::INTEGER                                            AS total_orders,
    SUM(CASE WHEN order_status = 'RTO' THEN 1 ELSE 0 END)::INTEGER AS rto_orders,
    SUM(CASE WHEN order_status = 'Returned' THEN 1 ELSE 0 END)::INTEGER AS returned_orders,
    ROUND(
        SUM(CASE WHEN order_status IN ('RTO', 'Returned') THEN 1 ELSE 0 END)::NUMERIC / NULLIF(COUNT(*), 0),
        4
    )                                                            AS total_return_rto_rate,
    SUM(net_realized_revenue_usd)::NUMERIC(12, 2)               AS net_realized_revenue_usd,
    SUM(total_leakage_usd)::NUMERIC(12, 2)                       AS total_leakage_usd,
    SUM(contribution_margin_usd)::NUMERIC(12, 2)                 AS contribution_margin_usd
FROM analytics.v_order_economics
GROUP BY payment_mode, shipping_zone;

CREATE OR REPLACE VIEW analytics.v_channel_category_profitability AS
WITH order_cat AS (
    SELECT
        o.channel,
        p.category,
        COUNT(DISTINCT o.order_id)::INTEGER                      AS orders_count,
        SUM(i.quantity)::INTEGER                                 AS gross_units,
        SUM(i.unit_price_usd * i.quantity - i.line_discount_usd)::NUMERIC(12, 2) AS net_billed_usd,
        SUM(i.line_cogs_usd)::NUMERIC(12, 2)                     AS cogs_usd,
        SUM(o.forward_shipping_usd + o.gateway_fee_usd + o.cod_handling_fee_usd)::NUMERIC(12, 2) AS order_ops_cost_usd
    FROM analytics.fact_orders o
    JOIN analytics.fact_order_items i ON i.order_id = o.order_id
    JOIN analytics.dim_products p     ON p.sku_id = i.sku_id
    GROUP BY o.channel, p.category
),
ret_cat AS (
    SELECT
        o.channel,
        p.category,
        SUM(r.refund_amount_usd)::NUMERIC(12, 2)                 AS refund_usd,
        SUM(r.reverse_shipping_usd + r.writeoff_loss_usd)::NUMERIC(12, 2) AS return_cost_usd
    FROM analytics.fact_returns r
    JOIN analytics.fact_orders o  ON o.order_id = r.order_id
    JOIN analytics.dim_products p ON p.sku_id = r.sku_id
    GROUP BY o.channel, p.category
),
spend_cat AS (
    SELECT
        channel,
        category,
        SUM(ad_spend_usd)::NUMERIC(12, 2)                        AS ad_spend_usd,
        SUM(impressions)::BIGINT                                 AS impressions,
        SUM(clicks)::BIGINT                                      AS clicks
    FROM analytics.fact_ad_spend
    GROUP BY channel, category
)
SELECT
    COALESCE(oc.channel, sc.channel)                             AS channel,
    COALESCE(oc.category, sc.category)                           AS category,
    COALESCE(oc.orders_count, 0)                                 AS orders_count,
    COALESCE(oc.gross_units, 0)                                  AS gross_units,
    (COALESCE(oc.net_billed_usd, 0) - COALESCE(rc.refund_usd, 0))::NUMERIC(12, 2) AS net_realized_revenue_usd,
    COALESCE(oc.cogs_usd, 0)::NUMERIC(12, 2)                     AS cogs_usd,
    (COALESCE(oc.order_ops_cost_usd, 0) + COALESCE(rc.return_cost_usd, 0))::NUMERIC(12, 2) AS ops_and_return_cost_usd,
    COALESCE(sc.ad_spend_usd, 0)::NUMERIC(12, 2)                 AS ad_spend_usd,
    (
        (COALESCE(oc.net_billed_usd, 0) - COALESCE(rc.refund_usd, 0))
        - COALESCE(oc.cogs_usd, 0)
        - COALESCE(oc.order_ops_cost_usd, 0)
        - COALESCE(rc.return_cost_usd, 0)
        - COALESCE(sc.ad_spend_usd, 0)
    )::NUMERIC(12, 2)                                            AS net_profit_after_ads_usd,
    CASE
        WHEN COALESCE(sc.ad_spend_usd, 0) = 0 THEN NULL
        ELSE ROUND((COALESCE(oc.net_billed_usd, 0) - COALESCE(rc.refund_usd, 0)) / sc.ad_spend_usd, 2)
    END                                                          AS mer_ratio
FROM order_cat oc
FULL OUTER JOIN ret_cat rc   ON rc.channel = oc.channel AND rc.category = oc.category
FULL OUTER JOIN spend_cat sc ON sc.channel = COALESCE(oc.channel, rc.channel) AND sc.category = COALESCE(oc.category, rc.category);
