# D2C E-Commerce True Net-Margin & Return-Leakage Analyzer

End-to-end portfolio audit pipeline modeling **USD-denominated** D2C unit economics across **Prepaid vs. COD**, **shipping zones (`Zone_A`-`Zone_E`)**, **RTO/return drag**, **restock write-offs**, and **channel/category ad spend**.

## Stack
- **Python 3.13** (`numpy`, `pandas`, `psycopg`, `PyYAML`, `openpyxl`, `pytest`)
- **PostgreSQL 18** (`analytics` star schema, `NUMERIC(12, 2)`, `CHECK` constraints, SQL audit views)
- **Excel** (`outputs/ecom_margin_audit_report.xlsx` - minimalist navy/teal/crimson formatting)
- **Power BI** (Executive Margin Bridge, SKU Quadrant Matrix, COD/Zone Leakage, Channel P&L)

## Quickstart
1. Create database `ecom_margin_audit` in PostgreSQL 18 and copy `.env.example` to `.env`.
2. Apply schema & views: `psql -U postgres -d ecom_margin_audit -f sql/01_schema.sql` and `sql/02_views_margin_audit.sql`.
3. Run `python src/generate_ecom_data.py --orders 6000 --seed 42`, `python src/load_to_postgres.py --batch-id BATCH_2026_Q4_01 --replace-batch`, `python src/export_audit_workbook.py`, and `pytest -v`.
