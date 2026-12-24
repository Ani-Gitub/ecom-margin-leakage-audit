from __future__ import annotations

import argparse
from pathlib import Path
import numpy as np
import pandas as pd
import yaml


def load_rules(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic D2C e-commerce data.")
    parser.add_argument("--orders", type=int, default=6000, help="Number of orders to generate.")
    parser.add_argument("--seed", type=int, default=42, help="Random seed.")
    parser.add_argument("--batch-id", type=str, default="BATCH_2026_Q4_01", help="Batch ID.")
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1]
    rules = load_rules(root / "config" / "business_rules.yaml")
    out_dir = root / "data" / "generated"
    out_dir.mkdir(parents=True, exist_ok=True)

    rng = np.random.default_rng(args.seed)

    # 1. Products (includes Margin Trap, COD-heavy, and Star SKUs)
    products = pd.DataFrame([
        ("SKU-101", "Merino Everyday Tee", "Apparel", 38.00, 12.50, "Light", 0.85, True),
        ("SKU-102", "Sculpt Compression Legging", "Apparel", 74.00, 24.00, "Light", 0.80, True),
        ("SKU-103", "Structured Wool Overshirt", "Apparel", 128.00, 56.00, "Medium", 0.70, True),
        ("SKU-201", "Ceramic Pour-Over Kettle", "Home", 68.00, 29.00, "Heavy", 0.55, True),
        ("SKU-202", "Fluted Glass Carafe Set", "Home", 44.00, 19.50, "Heavy", 0.45, True),
        ("SKU-301", "Peptide Barrier Serum", "Beauty", 52.00, 11.00, "Light", 0.25, True),
        ("SKU-302", "Botanical Clay Mask", "Beauty", 34.00, 8.20, "Light", 0.20, True),
        ("SKU-401", "Everyday Canvas Tote", "Accessories", 29.00, 16.50, "Light", 0.90, True),
        ("SKU-402", "Weekender Duffle Bag", "Accessories", 115.00, 43.00, "Medium", 0.75, True),
        ("SKU-501", "Insulated Trail Flask", "Gear", 42.00, 14.00, "Medium", 0.88, True),
    ], columns=[
        "sku_id", "product_name", "category", "mrp_usd",
        "landed_cogs_usd", "weight_tier", "restockable_pct", "is_active"
    ])
    products["batch_id"] = args.batch_id

    channels = ["Meta_Ads", "Google_Search", "TikTok_Shop", "Email_CRM", "Organic"]
    channel_probs = [0.34, 0.26, 0.16, 0.14, 0.10]

    zones = list(rules["shipping_zones"].keys())
    zone_probs = [0.24, 0.25, 0.20, 0.17, 0.14]

    dates = pd.date_range("2026-07-01", "2026-12-20", freq="D")
    order_dates = rng.choice(dates, size=args.orders)

    promo_choices = [None, "WELCOME15", "FLASH25", "VIP10", "CLEARANCE30"]
    promo_probs = [0.42, 0.18, 0.15, 0.15, 0.10]

    order_rows = []
    item_rows = []
    return_rows = []

    sku_ids = products["sku_id"].tolist()
    sku_probs = [0.16, 0.13, 0.08, 0.10, 0.07, 0.14, 0.11, 0.09, 0.05, 0.07]
    sku_lookup = products.set_index("sku_id").to_dict("index")

    pay_rules = rules["payment_modes"]
    zone_rules = rules["shipping_zones"]
    ret_rules = rules["return_economics"]

    for i in range(args.orders):
        order_id = f"ORD-{i + 1:06d}"
        o_date = pd.Timestamp(order_dates[i]).date()
        channel = str(rng.choice(channels, p=channel_probs))
        zone = str(rng.choice(zones, p=zone_probs))

        # COD is more likely on TikTok/Meta and in outer zones
        cod_prob = 0.22 + (0.14 if channel == "TikTok_Shop" else 0.0) + (0.12 if zone in ("Zone_D", "Zone_E") else 0.0)
        payment_mode = "COD" if rng.random() < min(cod_prob, 0.72) else "Prepaid"

        promo = rng.choice(promo_choices, p=promo_probs)
        promo_disc_rate = {
            None: 0.0,
            "WELCOME15": 0.15,
            "FLASH25": 0.25,
            "VIP10": 0.10,
            "CLEARANCE30": 0.30,
        }[promo]

        n_items = int(rng.choice([1, 1, 2, 3], p=[0.55, 0.22, 0.16, 0.07]))
        chosen_skus = rng.choice(sku_ids, size=n_items, replace=False, p=sku_probs)

        gross_order = 0.0
        order_disc = 0.0
        order_cogs = 0.0
        temp_items = []

        for j, sku in enumerate(chosen_skus):
            info = sku_lookup[sku]
            qty = int(rng.choice([1, 1, 1, 2], p=[0.72, 0.14, 0.08, 0.06]))
            unit_price = float(info["mrp_usd"])
            line_gross = round(unit_price * qty, 2)
            line_disc = round(line_gross * promo_disc_rate, 2)
            line_cogs = round(float(info["landed_cogs_usd"]) * qty, 2)

            gross_order += line_gross
            order_disc += line_disc
            order_cogs += line_cogs

            item_id = f"{order_id}-L{j + 1}"
            temp_items.append((item_id, sku, qty, unit_price, line_disc, line_cogs))

        gross_order = round(gross_order, 2)
        order_disc = round(order_disc, 2)
        net_payable = max(gross_order - order_disc, 0.0)

        p_cfg = pay_rules[payment_mode]
        z_cfg = zone_rules[zone]

        gateway_fee = round(net_payable * float(p_cfg["gateway_fee_pct"]) + float(p_cfg["fixed_fee_usd"]), 2) if payment_mode == "Prepaid" else 0.0
        cod_fee = round(float(p_cfg["cod_handling_fee_usd"]), 2)
        fwd_ship = round(float(z_cfg["forward_cost_usd"]) * (1.0 + 0.12 * (n_items - 1)), 2)

        # Status & return/RTO modeling
        rto_rate = np.clip(float(z_cfg["base_return_rate"]) + float(p_cfg["rto_bias"]), 0.03, 0.55)
        roll = rng.random()

        if payment_mode == "COD" and roll < rto_rate * 0.72:
            status = "RTO"
        elif roll < rto_rate:
            status = "Returned"
        else:
            status = "Delivered"

        order_rows.append((
            order_id, o_date, channel, payment_mode, zone, promo,
            gross_order, order_disc, gateway_fee, cod_fee, fwd_ship,
            status, args.batch_id
        ))

        for item_id, sku, qty, unit_price, line_disc, line_cogs in temp_items:
            item_rows.append((item_id, order_id, sku, qty, unit_price, line_disc, line_cogs, args.batch_id))

            if status in ("RTO", "Returned"):
                ret_qty = qty if status == "RTO" else int(rng.integers(1, qty + 1))
                ret_type = "RTO" if status == "RTO" else "Customer_Return"

                if ret_type == "RTO":
                    reason = "RTO_Refused" if rng.random() < 0.78 else "Damaged"
                    rev_ship = round(fwd_ship * (float(z_cfg["rto_multiplier"]) - 1.0) / n_items, 2)
                else:
                    reason = str(rng.choice(["Size_Fit", "Damaged", "Changed_Mind"], p=[0.48, 0.22, 0.30]))
                    rev_ship = round(float(z_cfg["forward_cost_usd"]) * float(ret_rules["customer_return_shipping_multiplier"]) / n_items, 2)

                unit_net = max((unit_price * qty - line_disc) / qty, 0.0)
                refund = round(unit_net * ret_qty, 2) if payment_mode == "Prepaid" else 0.0

                writeoff_pct = float(
                    ret_rules["reason_writeoff_overrides"].get(
                        reason, ret_rules["default_restock_writeoff_pct"]
                    )
                )
                # Beauty products have lower restockability
                if sku_lookup[sku]["category"] == "Beauty":
                    writeoff_pct = min(0.95, writeoff_pct + 0.15)

                writeoff_loss = round((line_cogs / qty) * ret_qty * writeoff_pct, 2)
                ret_date = o_date + pd.Timedelta(days=int(rng.integers(3, 18)))

                return_rows.append((
                    f"RET-{item_id}", order_id, item_id, sku, ret_date,
                    ret_type, reason, ret_qty, refund, rev_ship, writeoff_loss,
                    args.batch_id
                ))

    orders_df = pd.DataFrame(order_rows, columns=[
        "order_id", "order_date", "channel", "payment_mode", "shipping_zone", "promo_code",
        "gross_order_usd", "order_discount_usd", "gateway_fee_usd", "cod_handling_fee_usd",
        "forward_shipping_usd", "order_status", "batch_id"
    ])
    items_df = pd.DataFrame(item_rows, columns=[
        "order_item_id", "order_id", "sku_id", "quantity", "unit_price_usd",
        "line_discount_usd", "line_cogs_usd", "batch_id"
    ])
    returns_df = pd.DataFrame(return_rows, columns=[
        "return_id", "order_id", "order_item_id", "sku_id", "return_date",
        "return_type", "return_reason", "returned_qty", "refund_amount_usd",
        "reverse_shipping_usd", "writeoff_loss_usd", "batch_id"
    ])

    # 2. Daily Ad Spend by channel & category
    spend_rows = []
    categories = sorted(products["category"].unique().tolist())
    cat_spend_weights = {"Apparel": 0.34, "Home": 0.22, "Beauty": 0.20, "Accessories": 0.14, "Gear": 0.10}
    ch_daily_base = {"Meta_Ads": 420.0, "Google_Search": 310.0, "TikTok_Shop": 210.0, "Email_CRM": 35.0, "Organic": 0.0}

    for d in dates:
        d_str = d.date()
        for ch, base in ch_daily_base.items():
            for cat in categories:
                spend = 0.0 if base == 0.0 else round(base * cat_spend_weights[cat] * float(rng.uniform(0.75, 1.35)), 2)
                impressions = int(spend * float(rng.uniform(45, 85)))
                clicks = int(impressions * float(rng.uniform(0.012, 0.035)))
                spend_rows.append((
                    f"SPD-{d.strftime('%Y%m%d')}-{ch[:4]}-{cat[:3]}",
                    d_str, ch, cat, spend, impressions, clicks, args.batch_id
                ))

    spend_df = pd.DataFrame(spend_rows, columns=[
        "spend_id", "spend_date", "channel", "category", "ad_spend_usd",
        "impressions", "clicks", "batch_id"
    ])

    products.to_csv(out_dir / "dim_products.csv", index=False)
    orders_df.to_csv(out_dir / "fact_orders.csv", index=False)
    items_df.to_csv(out_dir / "fact_order_items.csv", index=False)
    returns_df.to_csv(out_dir / "fact_returns.csv", index=False)
    spend_df.to_csv(out_dir / "fact_ad_spend.csv", index=False)

    print(f"Generated batch={args.batch_id} in {out_dir}")
    print(f"  dim_products:     {len(products):,}")
    print(f"  fact_orders:      {len(orders_df):,}")
    print(f"  fact_order_items: {len(items_df):,}")
    print(f"  fact_returns:     {len(returns_df):,}")
    print(f"  fact_ad_spend:    {len(spend_df):,}")


if __name__ == "__main__":
    main()
