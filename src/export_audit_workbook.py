from __future__ import annotations

import os
from pathlib import Path
import pandas as pd
import psycopg
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


def load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())


def write_df_sheet(ws, title: str, df: pd.DataFrame) -> None:
    navy = "102A43"
    teal = "1F6F6B"
    crimson = "9B2C2C"
    zebra = "F7F9FB"
    border_gray = "D9E2EC"

    ws.views.sheetView[0].showGridLines = True

    ws["A1"] = title
    ws["A1"].font = Font(name="Calibri", size=14, bold=True, color=navy)
    ws.row_dimensions[1].height = 26

    headers = list(df.columns)
    header_fill = PatternFill("solid", fgColor=navy)
    for c_idx, col in enumerate(headers, start=1):
        cell = ws.cell(row=3, column=c_idx, value=col)
        cell.fill = header_fill
        cell.font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[3].height = 24

    zebra_fill = PatternFill("solid", fgColor=zebra)
    for r_idx, row in enumerate(df.itertuples(index=False), start=4):
        is_zebra = (r_idx % 2 == 1)
        for c_idx, val in enumerate(row, start=1):
            col_name = headers[c_idx - 1]
            cell = ws.cell(row=r_idx, column=c_idx, value=val)
            cell.font = Font(name="Calibri", size=10, color="1F2933")
            if is_zebra:
                cell.fill = zebra_fill

            if col_name.endswith("_usd"):
                cell.number_format = "$#,##0.00"
                cell.alignment = Alignment(horizontal="right")
                if isinstance(val, (int, float)) and val < 0 and ("margin" in col_name or "profit" in col_name):
                    cell.font = Font(name="Calibri", size=10, bold=True, color=crimson)
            elif col_name.endswith("_pct") or col_name.endswith("_rate"):
                cell.number_format = "0.0%"
                cell.alignment = Alignment(horizontal="right")
            elif col_name == "quadrant_tag":
                quadrant_colors = {
                    "Star_SKU": teal,              # 1F6F6B
                    "High_Margin_Niche": "2B6CB0", # steel blue
                    "Volume_Drain": "B7791F",      # muted amber
                    "Bleeder_SKU": crimson,        # 9B2C2C
                    "Unclassified": "627D98",      # slate
                }
                cell.font = Font(
                    name="Calibri",
                    size=10,
                    bold=True,
                    color=quadrant_colors.get(str(val), crimson),
                )
                cell.alignment = Alignment(horizontal="center")

    ws.freeze_panes = "A4"
    ws.auto_filter.ref = f"A3:{get_column_letter(max(len(headers), 1))}{max(len(df) + 3, 3)}"

    for c_idx, col in enumerate(headers, start=1):
        max_len = max([len(col)] + [len(str(v)) for v in df[col].head(200).tolist()])
        ws.column_dimensions[get_column_letter(c_idx)].width = min(max(max_len + 4, 14), 34)


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    load_dotenv(root / ".env")

    conn_str = (
        f"host={os.getenv('PGHOST', 'localhost')} "
        f"port={os.getenv('PGPORT', '5432')} "
        f"dbname={os.getenv('PGDATABASE', 'ecom_margin_audit')} "
        f"user={os.getenv('PGUSER', 'postgres')} "
        f"password={os.getenv('PGPASSWORD', '')}"
    )

    with psycopg.connect(conn_str) as conn:
        sku_df = pd.read_sql("SELECT * FROM analytics.v_sku_quadrant_audit ORDER BY sku_contribution_usd DESC", conn)
        zone_df = pd.read_sql("SELECT * FROM analytics.v_payment_zone_leakage ORDER BY total_leakage_usd DESC", conn)
        chan_df = pd.read_sql("SELECT * FROM analytics.v_channel_category_profitability ORDER BY net_profit_after_ads_usd DESC", conn)
        monthly_df = pd.read_sql(
            """
            SELECT
                order_month,
                COUNT(*)::INTEGER AS orders,
                SUM(gross_order_usd)::NUMERIC(12, 2) AS gross_order_usd,
                SUM(net_realized_revenue_usd)::NUMERIC(12, 2) AS net_realized_revenue_usd,
                SUM(total_cogs_usd)::NUMERIC(12, 2) AS total_cogs_usd,
                SUM(total_leakage_usd)::NUMERIC(12, 2) AS total_leakage_usd,
                SUM(contribution_margin_usd)::NUMERIC(12, 2) AS contribution_margin_usd
            FROM analytics.v_order_economics
            GROUP BY order_month
            ORDER BY order_month
            """,
            conn,
        )

    out_path = root / "outputs" / "ecom_margin_audit_report.xlsx"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()
    ws0 = wb.active
    ws0.title = "Executive_Summary"
    write_df_sheet(ws0, "Monthly Margin & Leakage Bridge (USD)", monthly_df)

    write_df_sheet(wb.create_sheet("SKU_Quadrants"), "SKU Quadrant Audit (USD)", sku_df)
    write_df_sheet(wb.create_sheet("COD_Zone_Leakage"), "Payment Mode & Zone Leakage (USD)", zone_df)
    write_df_sheet(wb.create_sheet("Channel_Category_PnL"), "Channel & Category Profitability (USD)", chan_df)

    wb.save(out_path)
    print(f"Exported workbook: {out_path}")


if __name__ == "__main__":
    main()
