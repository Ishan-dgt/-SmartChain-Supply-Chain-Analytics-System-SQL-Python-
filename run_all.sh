#!/usr/bin/env bash
# Rebuild everything from scratch:  bash run_all.sh
set -e
python python/01_generate_data.py     # 11 CSV tables -> data/
python python/02_analysis.py          # KPIs, Q1-Q10, forecast, charts -> images/, outputs/
python python/03_insights.py          # business answers -> docs/business_insights.md
python python/04_build_excel.py       # excel/SmartChain_Analytics_Report.xlsx
python sql/validate_in_sqlite.py      # optional: checks SQL logic against the CSVs
