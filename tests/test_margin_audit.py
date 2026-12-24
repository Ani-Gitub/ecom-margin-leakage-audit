from __future__ import annotations

import os
from pathlib import Path
import pandas as pd
import psycopg
import yaml


ROOT = Path(__file__).resolve().parents[1]


def load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())


def test_business_rules_config() -> None:
    cfg = yaml.safe_load((ROOT / "config" / "business_rules.yaml").read_text(encoding="utf-8"))
    assert cfg["currency"]["code"] == "USD"
    assert set(cfg["payment_modes"].keys()) == {"Prepaid", "COD"}
    assert len(cfg["shipping_zones"]) == 5


def test_generated_csv_counts_and_keys() -> None:
    gen = ROOT / "data" / "generated"
    products = pd.read_csv(gen / "dim_products.csv")
    orders = pd.read_csv(gen / "fact_orders.csv")
    items = pd.read_csv(gen / "fact_order_items.csv")
    returns = pd.read_csv(gen / "fact_returns.csv")

    assert len(products) == 10
    assert len(orders) == 6000
    assert set(items["order_id"]).issubset(set(orders["order_id"]))
    assert set(returns["order_id"]).issubset(set(orders["order_id"]))
    assert (items["quantity"] > 0).all()


def test_postgres_views_reconcile() -> None:
    load_dotenv(ROOT / ".env")
    conn_str = (
        f"host={os.getenv('PGHOST', 'localhost')} "
        f"port={os.getenv('PGPORT', '5432')} "
        f"dbname={os.getenv('PGDATABASE', 'ecom_margin_audit')} "
        f"user={os.getenv('PGUSER', 'postgres')} "
        f"password={os.getenv('PGPASSWORD', '')}"
    )
    with psycopg.connect(conn_str) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM analytics.v_order_economics;")
            order_cnt = cur.fetchone()[0]
            assert order_cnt == 6000

            cur.execute("SELECT COUNT(*) FROM analytics.v_sku_quadrant_audit;")
            sku_cnt = cur.fetchone()[0]
            assert sku_cnt == 10

            cur.execute("SELECT SUM(total_orders) FROM analytics.v_payment_zone_leakage;")
            zone_orders = cur.fetchone()[0]
            assert zone_orders == 6000
