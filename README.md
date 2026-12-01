# SmartChain - End-to-End Supply Chain Management & Analytics

A portfolio project for a fictional global retailer: 40 suppliers, 120 SKUs, 8 warehouses, 800 customers and **33,000+ synthetic records** across 11 relational tables (Jan 2025 - Nov 2026). It covers supplier management, inventory, warehousing, orders, logistics and demand forecasting, using **SQL (MySQL), Python, Excel and Power BI**.

![Executive preview](images/dashboard_preview_executive.png)

## Headline results
| KPI | Value |
|---|---|
| Total supply chain cost | $4,011,365 |
| On-time delivery | 83.2% |
| Order fulfilment rate | 92.2% |
| Perfect order rate | 79.9% |
| Inventory turnover | 6.2x |
| Stockout rate (orders) | 4.4% |
| Warehouse utilisation | 83.2% |

Key findings: a few chronically under-stocked SKUs, three over-capacity warehouses (Chicago, Dallas, Mumbai) with ~27% late shipments vs ~9% elsewhere, and 8 under-performing suppliers. Full answers to the 10 business questions: [`docs/business_insights.md`](docs/business_insights.md).

## Project structure
```
data/        11 CSV tables (generated)
sql/         01_schema.sql, 02_load_data.sql, 03_analysis_queries.sql (CTEs, window functions), validate_in_sqlite.py
python/      01_generate_data.py, 02_analysis.py, 03_insights.py, 04_build_excel.py, SmartChain_Analysis.ipynb
excel/       SmartChain_Analytics_Report.xlsx (formula-driven KPIs, scorecards, charts, forecast, reorder list)
powerbi/     SmartChain_theme.json   (+ docs/powerbi_build_guide.md: model, DAX, 7 page layouts)
docs/        business_insights.md, data_model.md (ER + dictionary), powerbi_build_guide.md
images/      ER diagram, dashboard preview, analysis charts
outputs/     results.json, reorder_recommendations.csv, sku_forecast_next_3_months.csv
```

## Setup
```bash
pip install -r requirements.txt
bash run_all.sh                      # regenerates data, analysis, insights, Excel
```
**MySQL 8:**
```bash
mysql -u root -p < sql/01_schema.sql
mysql --local-infile=1 -u root -p smartchain < sql/02_load_data.sql      # run from project root
mysql -u root -p smartchain < sql/03_analysis_queries.sql
```
**Notebook:** `cd python && jupyter notebook SmartChain_Analysis.ipynb`
**Power BI:** follow `docs/powerbi_build_guide.md`.

## Method highlights
- **Supplier score** = 40% on-time + 30% quality + 20% fill rate + 10% lead-time adherence (At Risk < 70, Preferred >= 85).
- **Reorder engine:** ROP = avg daily demand x (promised + observed supplier delay) + 1.65 x demand sd x sqrt(lead time); orders sized to 30 days of cover, net of open POs.
- **Forecast:** Ridge regression (trend + month-of-year) per category, validated on a 3-month hold-out against a seasonal-naive baseline.
- **Cost model:** procurement + transport + warehousing + inventory carrying (20%/yr). Delay penalty = 4% of delayed order value.

## Validation & honest limitations
- Excel formulas recalculated with 0 errors (44,807 formulas); Excel, Python and SQL KPI results were cross-checked and agree.
- SQL queries were validated on SQLite with MySQL date functions shimmed (`sql/validate_in_sqlite.py`); they were **not executed on a live MySQL server** - run them there and report any syntax tweaks.
- The Power BI `.pbix`, real dashboard screenshots and the slide deck are **not included**: they need Power BI Desktop / your own presentation. DAX in the guide is untested in Power BI.
- Data is synthetic with deliberately seeded patterns; cost-penalty and carrying-rate assumptions are illustrative.
- Forecast is reliable at total level (hold-out MAPE ~10%) but noisy per category/SKU.
