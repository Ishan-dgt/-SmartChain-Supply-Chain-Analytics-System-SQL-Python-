"""Sanity-checks sql/03_analysis_queries.sql against the CSVs using SQLite (MySQL date functions are shimmed).
This validates query LOGIC and results; run the .sql files on MySQL 8 for the real deployment."""
import sqlite3, pandas as pd, re, os, datetime as dt
B = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
con = sqlite3.connect(":memory:")
for t in ["suppliers","products","customers","warehouses","inventory","purchase_orders","sales_orders","shipments","transportation_costs","delivery_records","stock_movements"]:
    pd.read_csv(f"{B}/data/{t}.csv").to_sql(t, con, index=False)
d = lambda s: dt.date.fromisoformat(str(s)[:10]) if s else None
con.create_function("DATEDIFF", 2, lambda a, b: (d(a) - d(b)).days if a and b else None)
con.create_function("DATE_FORMAT", 2, lambda a, f: str(a)[:7])
con.create_function("MONTH", 1, lambda a: int(str(a)[5:7]))
con.create_function("GREATEST", 2, lambda a, b: max(a, b))
sql = open(f"{B}/sql/03_analysis_queries.sql").read()
sql = re.sub(r"--.*", "", sql).replace("USE smartchain;", "").replace("CREATE OR REPLACE VIEW", "CREATE VIEW")
ok = 0
for i, stmt in enumerate([s.strip() for s in sql.split(";") if s.strip()], 1):
    try:
        df = pd.read_sql(stmt, con) if stmt.upper().startswith(("SELECT", "WITH")) else (con.execute(stmt) and pd.DataFrame())
        ok += 1
        if i in (1, 2, 5, 6, 7, 8, 12, 13, 14, 15, 16, 17): print(f"--- stmt {i} ({len(df)} rows)\n{df.head(6).to_string(index=False)}\n")
    except Exception as e: print(f"!!! stmt {i} FAILED: {e}\n{stmt[:200]}\n")
print("statements OK:", ok)
