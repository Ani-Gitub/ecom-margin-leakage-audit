
# D2C E-Commerce True Net-Margin & Return-Leakage Analyzer

End-to-end portfolio audit pipeline modeling **USD-denominated** D2C unit economics across **Prepaid vs. COD**, **shipping zones (`Zone_A`–`Zone_E`)**, **RTO/return drag**, **restock write-offs**, and **channel/category ad spend**—connecting **PostgreSQL 18** audit views, **Excel** reporting, and a **4-page Power BI** executive dashboard.

## Executive Snapshot (6,000-Order Audit Batch)

- **Net Realized Revenue:** `$400,959.65`
- **Contribution Margin:** `$145,864.05` (`50.55%` avg SKU margin; `30.69%` blended P&L contribution margin)
- **Total Margin Leakage:** `$84,682.50` (`$32,927.97` COD drag vs. `$51,754.53` prepaid leakage; `14.58%`–`14.60%` RTO/return rate)
- **Net Profit After Ads:** `($54,131.05)` (`2.26` MER on `$177,188.13` marketing spend—highlighting paid-acquisition drag)

## Stack

- **Python 3.13:** `numpy`, `pandas`, `psycopg`, `PyYAML`, `openpyxl`, `pytest`
- **PostgreSQL 18:** `analytics` star schema, `NUMERIC(12, 2)`, `CHECK` constraints, SQL audit views
- **Spreadsheets:** `outputs/ecom_margin_audit_report.xlsx` (minimalist navy/teal/crimson formatting)
- **Power BI:** 4-page executive suite (12px rounded cards, hairline `#CBD5E1` borders, subtle drop shadows; `dashboard/theme_margin_audit.json` kept at `radius: 6` for legacy slicers/headers with visual overrides in `.pbix`)

## Repository Structure

- `config/business_rules.yaml` — Unit-economics thresholds and gating rules
- `sql/01_schema.sql` & `sql/02_views_margin_audit.sql` — Star schema, constraints, and audit views
- `src/generate_ecom_data.py`, `src/load_to_postgres.py`, `src/export_audit_workbook.py` — Synthetic generator, idempotent batch loader, and Excel exporter
- `tests/test_margin_audit.py` — Automated audit and pipeline tests
- `outputs/ecom_margin_audit_report.xlsx` — Formatted Excel workbook
- `dashboard/dax_measures.dax` — DAX measures and quadrant gating logic
- `dashboard/screenshots/` — Exported PNG previews of all four Power BI pages
- `dashboard/ecom_margin_audit.pbix` & `dashboard/theme_margin_audit.json` — Local Power BI report and theme (currently untracked in Git by choice; keep locally or stage explicitly if publishing)

## Power BI Dashboard Walkthrough

1. **Executive Margin Bridge** — Waterfall bridge from gross order value to net contribution, paired with `Ranked Leakage Audit` and `Leakage Mix by Channel`.
   ![Executive Margin Bridge](dashboard/screenshots/01_executive_margin_bridge.png)
2. **SKU Quadrant Matrix** — Hybrid gating scatter plot (`Quadrant Subtitle` measure, average reference lines, 50% Y-axis gate) classifying SKUs into `Star_SKU`, `High_Margin_Niche`, `Volume_Drain`, and `Bleeder_SKU`.
   ![SKU Quadrant Matrix](dashboard/screenshots/02_sku_quadrant_matrix.png)
3. **COD & Zone Leakage** — Stacked COD vs. prepaid leakage bars and `Zone RTO & Return Rate Matrix` highlighting `Zone_D` and `Zone_E` drag.
   ![COD & Zone Leakage](dashboard/screenshots/03_cod_zone_leakage.png)
4. **Channel & Category P&L** — MER, ad spend, revenue, and diverging net-profit bars comparing organic/CRM retention against paid acquisition.
   ![Channel & Category P&L](dashboard/screenshots/04_channel_category_pnl.png)

## Key Takeaways & Recommendations

- **Cap paid-channel drag:** `Meta_Ads` (`-$35,785.91`), `Google_Search` (`-$23,547.18`), and `TikTok_Shop` (`-$17,227.08`) outweigh `Organic` (`+$11,433.69`) and `Email_CRM` (`+$10,995.43`); reallocate spend toward retention and strict MER guardrails.
- **Triage high-RTO zones:** Audit courier SLAs, address verification, and COD eligibility in `Zone_D` (`23.45%`) and `Zone_E` (`26.76%`).
- **Act on SKU quadrants:** Protect inventory on `Star_SKU` winners (`Merino Everyday Tee`, `Peptide Barrier Serum`) and review pricing/COGS on `Bleeder_SKU` items (`Everyday Canvas Tote`, `Structured Wool Overshirt`).

## Quickstart

1. Create database `ecom_margin_audit` in PostgreSQL 18 and copy `.env.example` to `.env`.
2. Apply schema & views: `psql -U postgres -d ecom_margin_audit -f sql/01_schema.sql` and `sql/02_views_margin_audit.sql`.
3. Run:
   ```bash
   python src/generate_ecom_data.py --orders 6000 --seed 42
   python src/load_to_postgres.py --batch-id BATCH_2026_Q4_01 --replace-batch
   python src/export_audit_workbook.py
   pytest -v
   ```
