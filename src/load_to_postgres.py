from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import pandas as pd
import psycopg


def load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())


def main() -> None:
    parser = argparse.ArgumentParser(description="Load generated CSVs into PostgreSQL.")
    parser.add_argument("--batch-id", type=str, default="BATCH_2026_Q4_01")
    parser.add_argument("--replace-batch", action="store_true")
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1]
    load_dotenv(root / ".env")
    data_dir = root / "data" / "generated"

    products = pd.read_csv(data_dir / "dim_products.csv")
    orders = pd.read_csv(data_dir / "fact_orders.csv")
    items = pd.read_csv(data_dir / "fact_order_items.csv")
    returns = pd.read_csv(data_dir / "fact_returns.csv")
    spend = pd.read_csv(data_dir / "fact_ad_spend.csv")

    summary = {
        "dim_products": int(len(products)),
        "fact_orders": int(len(orders)),
        "fact_order_items": int(len(items)),
        "fact_returns": int(len(returns)),
        "fact_ad_spend": int(len(spend)),
    }

    conn_str = (
        f"host={os.getenv('PGHOST', 'localhost')} "
        f"port={os.getenv('PGPORT', '5432')} "
        f"dbname={os.getenv('PGDATABASE', 'ecom_margin_audit')} "
        f"user={os.getenv('PGUSER', 'postgres')} "
        f"password={os.getenv('PGPASSWORD', '')}"
    )

    with psycopg.connect(conn_str) as conn:
        with conn.cursor() as cur:
            if args.replace_batch:
                cur.execute("DELETE FROM analytics.fact_returns WHERE batch_id = %s", (args.batch_id,))
                cur.execute("DELETE FROM analytics.fact_order_items WHERE batch_id = %s", (args.batch_id,))
                cur.execute("DELETE FROM analytics.fact_orders WHERE batch_id = %s", (args.batch_id,))
                cur.execute("DELETE FROM analytics.fact_ad_spend WHERE batch_id = %s", (args.batch_id,))
                cur.execute("DELETE FROM analytics.dim_products WHERE batch_id = %s", (args.batch_id,))
                cur.execute("DELETE FROM analytics.etl_batches WHERE batch_id = %s", (args.batch_id,))

            cur.execute(
                """
                INSERT INTO analytics.etl_batches (batch_id, currency_code, row_summary)
                VALUES (%s, 'USD', %s::jsonb)
                """,
                (args.batch_id, json.dumps(summary)),
            )

            cur.executemany(
                """
                INSERT INTO analytics.dim_products
                (sku_id, product_name, category, mrp_usd, landed_cogs_usd, weight_tier, restockable_pct, is_active, batch_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                products.itertuples(index=False, name=None),
            )

            orders_clean = orders.where(pd.notna(orders), None)
            cur.executemany(
                """
                INSERT INTO analytics.fact_orders
                (order_id, order_date, channel, payment_mode, shipping_zone, promo_code,
                 gross_order_usd, order_discount_usd, gateway_fee_usd, cod_handling_fee_usd,
                 forward_shipping_usd, order_status, batch_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                orders_clean.itertuples(index=False, name=None),
            )

            cur.executemany(
                """
                INSERT INTO analytics.fact_order_items
                (order_item_id, order_id, sku_id, quantity, unit_price_usd, line_discount_usd, line_cogs_usd, batch_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                items.itertuples(index=False, name=None),
            )

            if len(returns) > 0:
                cur.executemany(
                    """
                    INSERT INTO analytics.fact_returns
                    (return_id, order_id, order_item_id, sku_id, return_date, return_type,
                     return_reason, returned_qty, refund_amount_usd, reverse_shipping_usd,
                     writeoff_loss_usd, batch_id)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    returns.itertuples(index=False, name=None),
                )

            cur.executemany(
                """
                INSERT INTO analytics.fact_ad_spend
                (spend_id, spend_date, channel, category, ad_spend_usd, impressions, clicks, batch_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                spend.itertuples(index=False, name=None),
            )
        conn.commit()

    print(f"Loaded batch={args.batch_id} into analytics.*: {summary}")


if __name__ == "__main__":
    main()
