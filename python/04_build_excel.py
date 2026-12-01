"""Builds excel/SmartChain_Analytics_Report.xlsx - formula-driven KPI workbook over the project data."""
import pandas as pd, numpy as np, json, os
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter as L
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.worksheet.table import Table, TableStyleInfo

B = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
R = json.load(open(f"{B}/outputs/results.json")); QA = json.load(open(f"{B}/outputs/insights.json"))
rd = lambda n, d=(): pd.read_csv(f"{B}/data/{n}.csv", parse_dates=list(d))
so = rd("sales_orders", ["order_date"]); prod = rd("products"); cust = rd("customers"); sup = rd("suppliers"); wh = rd("warehouses")
inv = rd("inventory"); po = rd("purchase_orders", ["po_date","approval_date","expected_date","received_date"])
shp = rd("shipments", ["ship_date","promised_date","delivered_date"]); tc = rd("transportation_costs"); dl = rd("delivery_records")

F = "Arial"; TEAL = "00798C"; DARK = "1F2D3D"
hfont = Font(name=F, bold=True, color="FFFFFF", size=10); hfill = PatternFill("solid", fgColor=DARK)
base = Font(name=F, size=10); bold = Font(name=F, size=10, bold=True); inp = Font(name=F, size=10, color="0000FF", bold=True)
title = Font(name=F, size=16, bold=True, color=TEAL); sub = Font(name=F, size=10, italic=True, color="666666")
thin = Side(style="thin", color="D0D5DA"); box = Border(left=thin, right=thin, top=thin, bottom=thin)
yellow = PatternFill("solid", fgColor="FFF2CC"); card = PatternFill("solid", fgColor="EAF4F6")
red, amber, green = [PatternFill("solid", bgColor=c, fgColor=c) for c in ("F4B6B6", "FCE5A6", "BFE5C8")]
wb = Workbook(); wb.remove(wb.active)

def header(ws, row, vals, start=1):
    for i, v in enumerate(vals):
        c = ws.cell(row, start + i, v); c.font = hfont; c.fill = hfill; c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True); c.border = box
def widths(ws, ws_w):
    for i, w in enumerate(ws_w, 1): ws.column_dimensions[L(i)].width = w
def setc(ws, ref, val, fmt=None, font=base, fill=None, align=None):
    c = ws[ref]; c.value = val; c.font = font
    if fmt: c.number_format = fmt
    if fill: c.fill = fill
    if align: c.alignment = align
    return c

# ============================================================ DATA SHEETS (built first so formulas can reference them)
DS = {}
def data_sheet(name, df, fmt_map, formulas):
    """df -> sheet; formulas = [(header, lambda r(row)->formula string, number_format)]"""
    ws = wb.create_sheet(name); cols = list(df.columns); header(ws, 1, cols + [f[0] for f in formulas])
    for r, row in enumerate(df.itertuples(index=False), 2):
        for j, v in enumerate(row, 1):
            if isinstance(v, float) and np.isnan(v): v = None
            elif isinstance(v, pd.Timestamp): v = None if pd.isna(v) else v.to_pydatetime()
            elif pd.isna(v) if not isinstance(v, (list, tuple)) else False: v = None
            ws.cell(r, j, v)
    n = len(df); idx = {c: L(i + 1) for i, c in enumerate(cols)}
    for k, (h, fn, nf) in enumerate(formulas):
        col = len(cols) + 1 + k; idx[h] = L(col)
    for r in range(2, n + 2):
        for k, (h, fn, nf) in enumerate(formulas):
            c = ws.cell(r, len(cols) + 1 + k, fn(r, idx)); c.number_format = nf or "General"
    for c, nf in fmt_map.items():
        for r in range(2, n + 2): ws[f"{idx[c]}{r}"].number_format = nf
    ws.freeze_panes = "A2"; ws.sheet_properties.tabColor = "95A5A6"
    for i in range(1, len(cols) + len(formulas) + 1): ws.column_dimensions[L(i)].width = 15
    ws.auto_filter.ref = f"A1:{L(len(cols)+len(formulas))}{n+1}"
    DS[name] = dict(idx=idx, n=n)
    return ws
def rng(sheet, col): d = DS[sheet]; return f"{sheet}!${d['idx'][col]}$2:${d['idx'][col]}${d['n']+1}"

# --- orders
o = so.merge(prod[["product_id","category","unit_cost"]], on="product_id").merge(cust[["customer_id","region"]], on="customer_id").rename(columns={"region": "customer_region"})
o["month"] = o.order_date.dt.strftime("%Y-%m")
o = o[["order_id","order_date","month","customer_id","customer_region","product_id","category","warehouse_id","quantity","fulfilled_qty","unit_price","discount_pct","unit_cost","order_value","order_status","cancel_reason","stockout_flag","processing_days"]]
data_sheet("Data_Orders", o, {"order_date": "yyyy-mm-dd", "unit_price": "#,##0.00", "order_value": "#,##0.00"}, [
    ("fulfilled_value", lambda r, i: f"={i['fulfilled_qty']}{r}*{i['unit_price']}{r}*(1-{i['discount_pct']}{r})", "#,##0.00"),
    ("cogs", lambda r, i: f"={i['fulfilled_qty']}{r}*{i['unit_cost']}{r}", "#,##0.00"),
    ("in_full", lambda r, i: f'=IF(AND({i["order_status"]}{r}<>"Cancelled",{i["fulfilled_qty"]}{r}={i["quantity"]}{r}),1,0)', "0"),
    ("lost_revenue", lambda r, i: f'=IF({i["order_status"]}{r}="Cancelled",IF({i["cancel_reason"]}{r}="Out of Stock",{i["order_value"]}{r},0),({i["quantity"]}{r}-{i["fulfilled_qty"]}{r})*{i["unit_price"]}{r}*(1-{i["discount_pct"]}{r}))', "#,##0.00")])
# --- shipments
s = shp.merge(tc[["shipment_id","total_cost_usd"]], on="shipment_id").merge(so[["order_id","order_date","quantity","order_value"]], on="order_id").merge(dl[["shipment_id","damaged_flag"]], on="shipment_id", how="left")
s["ship_month"] = s.ship_date.dt.strftime("%Y-%m")
s = s[["shipment_id","order_id","warehouse_id","carrier","transport_mode","order_date","ship_date","promised_date","delivered_date","shipment_status","delay_reason","weight_kg","units_shipped","quantity","order_value","total_cost_usd","damaged_flag","ship_month"]].rename(columns={"quantity": "qty_ordered"})
dfmt = {c: "yyyy-mm-dd" for c in ["order_date","ship_date","promised_date","delivered_date"]}
data_sheet("Data_Shipments", s, dfmt, [
    ("delivery_days", lambda r, i: f'=IF({i["delivered_date"]}{r}="","",{i["delivered_date"]}{r}-{i["order_date"]}{r})', "0"),
    ("perfect_flag", lambda r, i: f'=IF(AND({i["shipment_status"]}{r}="On Time",{i["units_shipped"]}{r}>={i["qty_ordered"]}{r},{i["damaged_flag"]}{r}=0),1,0)', "0")])
# --- purchase orders
p = po[["po_id","supplier_id","product_id","warehouse_id","po_date","expected_date","received_date","qty_ordered","qty_received","defect_qty","unit_cost_po","po_value","po_status"]]
data_sheet("Data_PO", p, {c: "yyyy-mm-dd" for c in ["po_date","expected_date","received_date"]}, [
    ("days_late", lambda r, i: f'=IF({i["received_date"]}{r}="","",MAX(0,{i["received_date"]}{r}-{i["expected_date"]}{r}))', "0"),
    ("cycle_days", lambda r, i: f'=IF({i["received_date"]}{r}="","",{i["received_date"]}{r}-{i["po_date"]}{r})', "0"),
    ("on_time", lambda r, i: f'=IF({i["received_date"]}{r}="","",IF({i["received_date"]}{r}<={i["expected_date"]}{r},1,0))', "0"),
    ("received_value", lambda r, i: f'=IF({i["po_status"]}{r}="Received",{i["qty_received"]}{r}*{i["unit_cost_po"]}{r},0)', "#,##0.00")])
# --- inventory
v = inv.merge(prod[["product_id","product_name","category","unit_cost"]], on="product_id")[["inventory_id","product_id","product_name","category","warehouse_id","stock_on_hand","min_stock_level","reorder_point","max_stock_level","unit_cost"]]
data_sheet("Data_Inventory", v, {}, [
    ("stock_value", lambda r, i: f"={i['stock_on_hand']}{r}*{i['unit_cost']}{r}", "#,##0.00"),
    ("status", lambda r, i: f'=IF({i["stock_on_hand"]}{r}=0,"Stocked out",IF({i["stock_on_hand"]}{r}<{i["reorder_point"]}{r},"Below reorder point",IF({i["stock_on_hand"]}{r}>{i["max_stock_level"]}{r},"Overstock","Healthy")))', None),
    ("excess_units", lambda r, i: f"=MAX(0,{i['stock_on_hand']}{r}-{i['max_stock_level']}{r})", "0"),
    ("excess_value", lambda r, i: f"={i['excess_units']}{r}*{i['unit_cost']}{r}", "#,##0.00")])
data_sheet("Data_Warehouses", wh[["warehouse_id","warehouse_name","region","capacity_units","operating_cost_monthly_usd"]], {"operating_cost_monthly_usd": "#,##0"}, [])

# ============================================================ KPI SUMMARY
ws = wb.create_sheet("KPI Summary", 0); ws.sheet_view.showGridLines = False; ws.sheet_properties.tabColor = TEAL
widths(ws, [38, 18, 4, 38, 18, 4, 40])
setc(ws, "A1", "SmartChain - Supply Chain KPI Summary", font=title); setc(ws, "A2", "All figures are live formulas over the Data_* sheets. Blue cells are editable assumptions.", font=sub)
setc(ws, "A4", "ASSUMPTIONS", font=bold)
A = {}
for k, (lab, val, fmt, note) in enumerate([("Inventory carrying cost (% per year)", .20, "0%", "Industry rule of thumb 18-25%"),
        ("Delay penalty (% of delayed order value)", .04, "0.0%", "Credits, refunds, expedites - replace with finance actuals"),
        ("Months of history", 23, "0", "Jan 2025 - Nov 2026"), ("Safety-stock service level z-score", 1.65, "0.00", "95% service level (used in Python reorder engine)")], 5):
    setc(ws, f"A{k}", lab); setc(ws, f"B{k}", val, fmt, inp, yellow); setc(ws, f"D{k}", note, font=sub); A[lab[:5]] = f"'KPI Summary'!$B${k}"
CARRY, PEN, MON = "$B$5", "$B$6", "$B$7"
O = lambda c: rng("Data_Orders", c); S_ = lambda c: rng("Data_Shipments", c); P_ = lambda c: rng("Data_PO", c); I_ = lambda c: rng("Data_Inventory", c); W_ = lambda c: rng("Data_Warehouses", c)
def kpi_block(r0, heading, rows):
    setc(ws, f"A{r0}", heading, font=bold)
    for k, (lab, f, fmt) in enumerate(rows, r0 + 1):
        setc(ws, f"A{k}", lab); c = setc(ws, f"B{k}", f, fmt, bold, card); c.border = box
    return r0 + 1 + len(rows)
nxt = kpi_block(10, "SERVICE & FLOW KPIs", [
    ("Total orders", f"=COUNTA({O('order_id')})", "#,##0"),
    ("Revenue (shipped orders, $)", f'=SUMIFS({O("fulfilled_value")},{O("order_status")},"Delivered")+SUMIFS({O("fulfilled_value")},{O("order_status")},"In Transit")', "$#,##0"),
    ("Order fulfilment rate", f'=SUMIFS({O("in_full")},{O("order_status")},"<>Processing")/COUNTIFS({O("order_status")},"<>Processing")', "0.0%"),
    ("On-time delivery rate", f'=COUNTIFS({S_("shipment_status")},"On Time")/(COUNTIFS({S_("shipment_status")},"On Time")+COUNTIFS({S_("shipment_status")},"Delayed"))', "0.0%"),
    ("Average delivery time (days, order to delivery)", f"=AVERAGE({S_('delivery_days')})", "0.0"),
    ("Average order-to-ship time (days)", f'=AVERAGEIFS({O("processing_days")},{O("order_status")},"Delivered")', "0.0"),
    ("Stockout rate (orders)", f'=SUMIFS({O("stockout_flag")},{O("order_status")},"<>Processing")/COUNTIFS({O("order_status")},"<>Processing")', "0.0%"),
    ("Perfect order rate", f'=SUM({S_("perfect_flag")})/(COUNTA({O("order_id")})-COUNTIFS({O("order_status")},"Cancelled")-COUNTIFS({O("order_status")},"Processing"))', "0.0%"),
    ("Cancellation rate", f'=COUNTIFS({O("order_status")},"Cancelled")/COUNTA({O("order_id")})', "0.0%")])
nxt2 = kpi_block(nxt + 1, "INVENTORY, WAREHOUSE & SUPPLIER KPIs", [
    ("Inventory value at cost ($)", f"=SUM({I_('stock_value')})", "$#,##0"),
    ("Inventory turnover (x per year)", f"=(SUM({O('cogs')})/({MON}/12))/SUM({I_('stock_value')})", "0.0"),
    ("Warehouse utilisation (units stored / capacity)", f"=SUM({I_('stock_on_hand')})/SUM({W_('capacity_units')})", "0.0%"),
    ("Stockout rate (inventory positions at zero)", f'=COUNTIFS({I_("status")},"Stocked out")/COUNTA({I_("inventory_id")})', "0.0%"),
    ("Purchase order cycle time (days)", f"=AVERAGE({P_('cycle_days')})", "0.0"),
    ("Supplier on-time rate (received POs)", f"=AVERAGE({P_('on_time')})", "0.0%")])
# cost block (right side)
setc(ws, "D10", "SUPPLY CHAIN COST ($)", font=bold)
cost = [("Procurement (received POs)", f"=SUM({P_('received_value')})"), ("Transportation", f"=SUM({S_('total_cost_usd')})"),
        ("Warehousing (monthly cost x months)", f"=SUM({W_('operating_cost_monthly_usd')})*{MON}"), ("Inventory carrying cost", f"=SUM({I_('stock_value')})*{CARRY}*{MON}/12")]
for k, (lab, f) in enumerate(cost, 11): setc(ws, f"D{k}", lab); c = setc(ws, f"E{k}", f, "$#,##0", bold, card); c.border = box
setc(ws, "D15", "TOTAL SUPPLY CHAIN COST", font=bold); c = setc(ws, "E15", "=SUM(E11:E14)", "$#,##0", Font(name=F, size=11, bold=True, color="FFFFFF"), PatternFill("solid", fgColor=TEAL)); c.border = box
setc(ws, "D16", "Transportation as % of total"); setc(ws, "E16", "=E12/E15", "0.0%")
setc(ws, "D18", "ESTIMATED LOSSES ($)", font=bold)
loss = [("Delay penalties", f'=SUMIFS({S_("order_value")},{S_("shipment_status")},"Delayed")*{PEN}'), ("Excess inventory - carrying cost", f"=SUM({I_('excess_value')})*{CARRY}*{MON}/12"),
        ("Capital tied up in excess stock (one-off)", f"=SUM({I_('excess_value')})"), ("Lost revenue from stockouts", f"=SUM({O('lost_revenue')})")]
for k, (lab, f) in enumerate(loss, 19): setc(ws, f"D{k}", lab); c = setc(ws, f"E{k}", f, "$#,##0", bold, card); c.border = box
setc(ws, "D23", "Delayed shipments (count)"); setc(ws, "E23", f'=COUNTIFS({S_("shipment_status")},"Delayed")', "#,##0")
setc(ws, "D25", "Notes", font=bold); setc(ws, "D26", "Excess-stock capital is a balance-sheet figure; only its carrying cost is a P&L loss.", font=sub)
setc(ws, "D27", "Fulfilment/perfect-order denominators exclude orders still being processed.", font=sub)

# ============================================================ SUPPLIER SCORECARD
ws = wb.create_sheet("Supplier Scorecard", 1); ws.sheet_view.showGridLines = False; ws.sheet_properties.tabColor = TEAL
setc(ws, "A1", "Supplier Performance Scorecard", font=title); setc(ws, "A2", "Score = weights x (on-time, quality, fill rate, lead-time adherence). Edit the blue weights to re-rank.", font=sub)
setc(ws, "A4", "Weights", font=bold)
for k, (lab, w) in enumerate([("On-time delivery", .40), ("Quality (1 - 10 x defect rate)", .30), ("Fill rate", .20), ("Lead-time adherence", .10)], 5):
    setc(ws, f"A{k}", lab); setc(ws, f"B{k}", w, "0%", inp, yellow)
setc(ws, "A9", "Weights total"); setc(ws, "B9", "=SUM(B5:B8)", "0%", bold)
hdr = ["Supplier ID","Supplier","Country","Promised lead (days)","POs received","On-time %","Avg days late","Defect rate","Fill rate","Score (0-100)","Tier","Rank"]
header(ws, 11, hdr); widths(ws, [28, 26, 14, 12, 11, 11, 12, 11, 11, 12, 13, 8])
order = [x["supplier_id"] for x in R["supplier_scores"]]; rest = [x for x in sup.supplier_id if x not in order]
ids = order + rest; sm = sup.set_index("supplier_id")
for k, sid in enumerate(ids, 12):
    ws[f"A{k}"] = sid; ws[f"B{k}"] = sm.loc[sid, "supplier_name"]; ws[f"C{k}"] = sm.loc[sid, "country"]; ws[f"D{k}"] = int(sm.loc[sid, "promised_lead_time_days"])
    cnt = f'COUNTIFS({P_("supplier_id")},$A{k},{P_("po_status")},"Received")'
    ws[f"E{k}"] = f"={cnt}"
    ws[f"F{k}"] = f'=IF(E{k}=0,"n/a",SUMIFS({P_("on_time")},{P_("supplier_id")},$A{k})/E{k})'
    ws[f"G{k}"] = f'=IF(E{k}=0,"n/a",SUMIFS({P_("days_late")},{P_("supplier_id")},$A{k})/E{k})'
    ws[f"H{k}"] = f'=IF(E{k}=0,"n/a",SUMIFS({P_("defect_qty")},{P_("supplier_id")},$A{k},{P_("po_status")},"Received")/SUMIFS({P_("qty_received")},{P_("supplier_id")},$A{k},{P_("po_status")},"Received"))'
    ws[f"I{k}"] = f'=IF(E{k}=0,"n/a",SUMIFS({P_("qty_received")},{P_("supplier_id")},$A{k},{P_("po_status")},"Received")/SUMIFS({P_("qty_ordered")},{P_("supplier_id")},$A{k},{P_("po_status")},"Received"))'
    ws[f"J{k}"] = f'=IF(E{k}=0,"n/a",100*($B$5*F{k}+$B$6*MAX(0,1-H{k}*10)+$B$7*I{k}+$B$8*MAX(0,1-G{k}/D{k})))'
    ws[f"K{k}"] = f'=IF(E{k}=0,"n/a",IF(J{k}>=85,"Preferred",IF(J{k}>=70,"Acceptable","At Risk")))'
    ws[f"L{k}"] = f'=IF(E{k}=0,"",RANK(J{k},$J$12:$J${11+len(ids)}))'
    for c, nf in zip("EFGHIJL", ["0", "0.0%", "0.0", "0.0%", "0.0%", "0.0", "0"]): ws[f"{c}{k}"].number_format = nf
    for c in "ABCDEFGHIJKL": ws[f"{c}{k}"].font = base; ws[f"{c}{k}"].border = box
last = 11 + len(ids)
ws.conditional_formatting.add(f"K12:K{last}", CellIsRule(operator="equal", formula=['"At Risk"'], fill=red)); ws.conditional_formatting.add(f"K12:K{last}", CellIsRule(operator="equal", formula=['"Acceptable"'], fill=amber)); ws.conditional_formatting.add(f"K12:K{last}", CellIsRule(operator="equal", formula=['"Preferred"'], fill=green))
ws.freeze_panes = "A12"
ch = BarChart(); ch.type = "bar"; ch.title = "Supplier score (lowest first)"; ch.style = 10; ch.roundedCorners = False
ch.add_data(Reference(ws, min_col=10, min_row=11, max_row=last - len(rest)), titles_from_data=True); ch.set_categories(Reference(ws, min_col=2, min_row=12, max_row=last - len(rest)))
ch.legend = None; ch.x_axis.delete = False; ch.y_axis.delete = False; ch.height = 14; ch.width = 18; ch.y_axis.scaling.min = 0; ch.y_axis.scaling.max = 100; ch.x_axis.scaling.orientation = "maxMin"; ch.gapWidth = 40; ch.series[0].graphicalProperties.solidFill = "00798C"
ws.add_chart(ch, "N4")

# ============================================================ WAREHOUSE UTILISATION
ws = wb.create_sheet("Warehouse Utilisation", 2); ws.sheet_view.showGridLines = False; ws.sheet_properties.tabColor = TEAL
setc(ws, "A1", "Warehouse Operations", font=title); setc(ws, "A2", "Critical > 90% utilisation, Watch 75-90%, Healthy < 75%. Delay % = share of delivered shipments that were late.", font=sub)
header(ws, 4, ["Warehouse ID","Warehouse","Region","Units stored","Capacity (units)","Utilisation","Status","Avg order-to-ship (days)","Shipments","Delayed %","Stock value ($)"]); widths(ws, [13, 18, 16, 13, 15, 12, 11, 16, 11, 11, 15])
for k, wid in enumerate(wh.warehouse_id, 5):
    ws[f"A{k}"] = wid; ws[f"B{k}"] = f'=INDEX({W_("warehouse_name")},MATCH($A{k},{W_("warehouse_id")},0))'; ws[f"C{k}"] = f'=INDEX({W_("region")},MATCH($A{k},{W_("warehouse_id")},0))'
    ws[f"D{k}"] = f'=SUMIFS({I_("stock_on_hand")},{I_("warehouse_id")},$A{k})'; ws[f"E{k}"] = f'=INDEX({W_("capacity_units")},MATCH($A{k},{W_("warehouse_id")},0))'
    ws[f"F{k}"] = f"=D{k}/E{k}"; ws[f"G{k}"] = f'=IF(F{k}>0.9,"Critical",IF(F{k}>0.75,"Watch","Healthy"))'
    ws[f"H{k}"] = f'=AVERAGEIFS({O("processing_days")},{O("warehouse_id")},$A{k},{O("order_status")},"<>Cancelled")'
    ws[f"I{k}"] = f'=COUNTIFS({S_("warehouse_id")},$A{k},{S_("shipment_status")},"On Time")+COUNTIFS({S_("warehouse_id")},$A{k},{S_("shipment_status")},"Delayed")'
    ws[f"J{k}"] = f'=COUNTIFS({S_("warehouse_id")},$A{k},{S_("shipment_status")},"Delayed")/I{k}'; ws[f"K{k}"] = f'=SUMIFS({I_("stock_value")},{I_("warehouse_id")},$A{k})'
    for c, nf in zip("DEFHIJK", ["#,##0", "#,##0", "0.0%", "0.00", "#,##0", "0.0%", "$#,##0"]): ws[f"{c}{k}"].number_format = nf
    for c in "ABCDEFGHIJK": ws[f"{c}{k}"].font = base; ws[f"{c}{k}"].border = box
ws.conditional_formatting.add("G5:G12", CellIsRule(operator="equal", formula=['"Critical"'], fill=red)); ws.conditional_formatting.add("G5:G12", CellIsRule(operator="equal", formula=['"Watch"'], fill=amber)); ws.conditional_formatting.add("G5:G12", CellIsRule(operator="equal", formula=['"Healthy"'], fill=green))
ws.conditional_formatting.add("J5:J12", CellIsRule(operator="greaterThan", formula=["0.2"], fill=red))
ch = BarChart(); ch.title = "Utilisation by warehouse"; ch.roundedCorners = False; ch.add_data(Reference(ws, min_col=6, min_row=4, max_row=12), titles_from_data=True); ch.set_categories(Reference(ws, min_col=2, min_row=5, max_row=12))
ch.legend = None; ch.x_axis.delete = False; ch.y_axis.delete = False; ch.y_axis.number_format = "0%"; ch.y_axis.scaling.min = 0; ch.y_axis.scaling.max = 1; ch.height = 8; ch.width = 15; ws.add_chart(ch, "A15")
ch = BarChart(); ch.title = "Delayed shipment % by warehouse"; ch.roundedCorners = False; ch.add_data(Reference(ws, min_col=10, min_row=4, max_row=12), titles_from_data=True); ch.set_categories(Reference(ws, min_col=2, min_row=5, max_row=12))
ch.legend = None; ch.x_axis.delete = False; ch.y_axis.delete = False; ch.y_axis.number_format = "0%"; ch.height = 8; ch.width = 15; ws.add_chart(ch, "H15")

# ============================================================ TRANSPORT
ws = wb.create_sheet("Transport & Delivery", 3); ws.sheet_view.showGridLines = False; ws.sheet_properties.tabColor = TEAL
setc(ws, "A1", "Transportation & Logistics", font=title)
header(ws, 3, ["Mode","Delivered shipments","Total cost ($)","Avg cost / shipment ($)","Cost per kg ($)","Avg delivery days","On-time %","Damaged %"]); widths(ws, [28, 14, 14, 16, 13, 14, 11, 11])
for k, m in enumerate(["Air", "Sea", "Road", "Rail"], 4):
    ws[f"A{k}"] = m; dm = f'{S_("transport_mode")},$A{k},{S_("shipment_status")},"<>In Transit"'
    ws[f"B{k}"] = f"=COUNTIFS({dm})"; ws[f"C{k}"] = f"=SUMIFS({S_('total_cost_usd')},{dm})"; ws[f"D{k}"] = f"=C{k}/B{k}"; ws[f"E{k}"] = f"=C{k}/SUMIFS({S_('weight_kg')},{dm})"
    ws[f"F{k}"] = f"=AVERAGEIFS({S_('delivery_days')},{S_('transport_mode')},$A{k})"; ws[f"G{k}"] = f'=COUNTIFS({S_("transport_mode")},$A{k},{S_("shipment_status")},"On Time")/B{k}'
    ws[f"H{k}"] = f'=SUMIFS({S_("damaged_flag")},{S_("transport_mode")},$A{k})/B{k}'
    for c, nf in zip("BCDEFGH", ["#,##0", "$#,##0", "$#,##0.00", "$#,##0.00", "0.0", "0.0%", "0.0%"]): ws[f"{c}{k}"].number_format = nf
    for c in "ABCDEFGH": ws[f"{c}{k}"].font = base; ws[f"{c}{k}"].border = box
header(ws, 10, ["Carrier","Delivered shipments","On-time %"])
for k, cr in enumerate(sorted(shp.carrier.unique()), 11):
    ws[f"A{k}"] = cr; ws[f"B{k}"] = f'=COUNTIFS({S_("carrier")},$A{k},{S_("shipment_status")},"<>In Transit")'; ws[f"C{k}"] = f'=COUNTIFS({S_("carrier")},$A{k},{S_("shipment_status")},"On Time")/B{k}'
    ws[f"C{k}"].number_format = "0.0%"
    for c in "ABC": ws[f"{c}{k}"].font = base; ws[f"{c}{k}"].border = box
ws.conditional_formatting.add("C11:C16", CellIsRule(operator="lessThan", formula=["0.83"], fill=amber))
header(ws, 19, ["Delay root cause","Delayed shipments","% of delays"])
causes = [c["delay_reason"] for c in R["delay_causes"]]
for k, c_ in enumerate(causes, 20):
    ws[f"A{k}"] = c_; ws[f"B{k}"] = f'=COUNTIFS({S_("delay_reason")},$A{k})'; ws[f"C{k}"] = f"=B{k}/SUM($B$20:$B${19+len(causes)})"; ws[f"C{k}"].number_format = "0.0%"
    for c in "ABC": ws[f"{c}{k}"].font = base; ws[f"{c}{k}"].border = box
ch = BarChart(); ch.type = "bar"; ch.title = "Delays by root cause"; ch.roundedCorners = False; ch.add_data(Reference(ws, min_col=2, min_row=19, max_row=19 + len(causes)), titles_from_data=True); ch.set_categories(Reference(ws, min_col=1, min_row=20, max_row=19 + len(causes)))
ch.legend = None; ch.x_axis.delete = False; ch.y_axis.delete = False; ch.height = 8; ch.width = 16; ws.add_chart(ch, "E10")
ch = BarChart(); ch.title = "Average cost per shipment by mode ($)"; ch.roundedCorners = False; ch.add_data(Reference(ws, min_col=4, min_row=3, max_row=7), titles_from_data=True); ch.set_categories(Reference(ws, min_col=1, min_row=4, max_row=7))
ch.legend = None; ch.x_axis.delete = False; ch.y_axis.delete = False; ch.height = 8; ch.width = 16; ws.add_chart(ch, "E28")

# ============================================================ MONTHLY TREND + FORECAST
ws = wb.create_sheet("Monthly Trend", 4); ws.sheet_view.showGridLines = False; ws.sheet_properties.tabColor = TEAL
setc(ws, "A1", "Monthly Trend", font=title)
header(ws, 3, ["Month","Orders","Units (non-cancelled)","Revenue ($)","Units 3-mo avg","Units MoM %","Late shipment % (by ship month)"]); widths(ws, [12, 10, 18, 14, 14, 12, 22])
months = sorted(o.month.unique())
for k, m in enumerate(months, 4):
    ws[f"A{k}"] = m; ws[f"B{k}"] = f"=COUNTIFS({O('month')},$A{k})"; ws[f"C{k}"] = f'=SUMIFS({O("quantity")},{O("month")},$A{k},{O("order_status")},"<>Cancelled")'
    ws[f"D{k}"] = f'=SUMIFS({O("fulfilled_value")},{O("month")},$A{k},{O("order_status")},"Delivered")+SUMIFS({O("fulfilled_value")},{O("month")},$A{k},{O("order_status")},"In Transit")'
    ws[f"E{k}"] = f"=AVERAGE(C{max(4,k-2)}:C{k})"; ws[f"F{k}"] = f'=IF(ROW()=4,"",C{k}/C{k-1}-1)' if k > 4 else ""
    ws[f"G{k}"] = f'=COUNTIFS({S_("ship_month")},$A{k},{S_("shipment_status")},"Delayed")/(COUNTIFS({S_("ship_month")},$A{k},{S_("shipment_status")},"Delayed")+COUNTIFS({S_("ship_month")},$A{k},{S_("shipment_status")},"On Time"))'
    for c, nf in zip("BCDEFG", ["#,##0", "#,##0", "$#,##0", "#,##0", "0.0%", "0.0%"]): ws[f"{c}{k}"].number_format = nf
    for c in "ABCDEFG": ws[f"{c}{k}"].font = base; ws[f"{c}{k}"].border = box
lm = 3 + len(months)
ch = LineChart(); ch.title = "Revenue by month ($)"; ch.roundedCorners = False; ch.add_data(Reference(ws, min_col=4, min_row=3, max_row=lm), titles_from_data=True); ch.set_categories(Reference(ws, min_col=1, min_row=4, max_row=lm))
ch.legend = None; ch.x_axis.delete = False; ch.y_axis.delete = False; ch.height = 8; ch.width = 18; ws.add_chart(ch, "I3")
ch = LineChart(); ch.title = "Late shipment % by ship month"; ch.roundedCorners = False; ch.add_data(Reference(ws, min_col=7, min_row=3, max_row=lm), titles_from_data=True); ch.set_categories(Reference(ws, min_col=1, min_row=4, max_row=lm))
ch.legend = None; ch.x_axis.delete = False; ch.y_axis.delete = False; ch.y_axis.number_format = "0%"; ch.height = 8; ch.width = 18; ws.add_chart(ch, "I20")

ws = wb.create_sheet("Demand Forecast", 5); ws.sheet_view.showGridLines = False; ws.sheet_properties.tabColor = TEAL
setc(ws, "A1", "Demand Forecast - units by category", font=title)
setc(ws, "A2", "History = live SUMIFS on Data_Orders. Forecast = Ridge regression (trend + month-of-year) run in Python, pasted as values (blue). Refresh by re-running python/02_analysis.py.", font=sub)
cats = sorted(prod.category.unique()); header(ws, 4, ["Month"] + cats + ["Total actual", "Total forecast"]); widths(ws, [12] + [13] * len(cats) + [13, 14])
fm = list(R["forecast_category"])
for k, m in enumerate(months, 5):
    ws[f"A{k}"] = m
    for j, c_ in enumerate(cats, 2): ws.cell(k, j, f'=SUMIFS({O("quantity")},{O("month")},$A{k},{O("category")},{L(j)}$4,{O("order_status")},"<>Cancelled")').number_format = "#,##0"
    ws.cell(k, len(cats) + 2, f"=SUM(B{k}:{L(len(cats)+1)}{k})").number_format = "#,##0"
    for j in range(1, len(cats) + 4): ws.cell(k, j).font = base; ws.cell(k, j).border = box
r0 = 5 + len(months)
for t, m in enumerate(fm):
    k = r0 + t; ws[f"A{k}"] = m[:7]
    for j, c_ in enumerate(cats, 2): ws.cell(k, j, R["forecast_category"][m][c_]).number_format = "#,##0"
    ws.cell(k, len(cats) + 3, f"=SUM(B{k}:{L(len(cats)+1)}{k})").number_format = "#,##0"
    for j in range(1, len(cats) + 4):
        ws.cell(k, j).font = inp if 2 <= j <= len(cats) + 1 else base; ws.cell(k, j).border = box
        if j <= len(cats) + 3: ws.cell(k, j).fill = yellow
# bridge: last actual month also seeds forecast line
ws.cell(r0 - 1, len(cats) + 3, f"={L(len(cats)+2)}{r0-1}").number_format = "#,##0"
ch = LineChart(); ch.title = "Total units: actual vs forecast"; ch.roundedCorners = False
ch.add_data(Reference(ws, min_col=len(cats) + 2, min_row=4, max_row=r0 + 2), titles_from_data=True); ch.add_data(Reference(ws, min_col=len(cats) + 3, min_row=4, max_row=r0 + 2), titles_from_data=True)
ch.set_categories(Reference(ws, min_col=1, min_row=5, max_row=r0 + 2)); ch.x_axis.delete = False; ch.y_axis.delete = False; ch.height = 9; ch.width = 20; ch.legend.overlay = False
ws.add_chart(ch, f"A{r0+5}")
bt = R["backtest_total"]; setc(ws, f"L{r0+5}", "Model accuracy (hold-out Sep-Nov 2026)", font=bold)
setc(ws, f"L{r0+6}", "Total demand MAPE"); setc(ws, f"M{r0+6}", bt["mape_total"], "0.0%", inp)
setc(ws, f"L{r0+7}", "Category avg MAPE (Ridge)"); setc(ws, f"M{r0+7}", bt["mape_category_avg"], "0.0%", inp)
setc(ws, f"L{r0+8}", "Category avg MAPE (seasonal-naive)"); setc(ws, f"M{r0+8}", bt["mape_naive_avg"], "0.0%", inp); ws.column_dimensions["L"].width = 34

# ============================================================ REORDER LIST
ws = wb.create_sheet("Reorder List", 6); ws.sheet_view.showGridLines = False; ws.sheet_properties.tabColor = TEAL
ro = pd.read_csv(f"{B}/outputs/reorder_recommendations.csv")
setc(ws, "A1", "Recommended Purchase Orders", font=title)
setc(ws, "A2", "From the demand-driven reorder engine (Python): ROP = avg daily demand x (promised + observed supplier delay) + z x demand sd x sqrt(lead time). Values, sorted by priority then days of cover.", font=sub)
heads = ["Inventory ID","Product ID","Product","Warehouse","Supplier","On hand","Open PO qty","Avg daily demand","Lead time (d)","Safety stock","Reorder point","Order qty","Order cost ($)","Days of cover","Priority"]
header(ws, 4, heads); widths(ws, [11, 11, 22, 10, 24, 9, 11, 13, 11, 10, 11, 10, 13, 11, 24])
for k, row in enumerate(ro.itertuples(index=False), 5):
    for j, v in enumerate(row, 1):
        c = ws.cell(k, j, None if (isinstance(v, float) and np.isnan(v)) else v); c.font = base; c.border = box
    for j, nf in [(8, "0.00"), (9, "0.0"), (13, "$#,##0"), (14, "0.0")]: ws.cell(k, j).number_format = nf
n_ro = 4 + len(ro)
ws.conditional_formatting.add(f"O5:O{n_ro}", FormulaRule(formula=['LEFT(O5,2)="P1"'], fill=red)); ws.conditional_formatting.add(f"O5:O{n_ro}", FormulaRule(formula=['LEFT(O5,2)="P2"'], fill=amber))
ws.freeze_panes = "A5"; ws.auto_filter.ref = f"A4:O{n_ro}"
setc(ws, "Q4", "Total order cost ($)", font=bold); setc(ws, "Q5", f"=SUM(M5:M{n_ro})", "$#,##0", bold, card); setc(ws, "Q6", "Lines to order", font=bold); setc(ws, "Q7", f"=COUNTA(A5:A{n_ro})", "0", bold, card); ws.column_dimensions["Q"].width = 20

# ============================================================ BUSINESS ANSWERS
ws = wb.create_sheet("Business Answers", 7); ws.sheet_view.showGridLines = False; ws.sheet_properties.tabColor = TEAL
setc(ws, "A1", "Answers to the 10 Business Questions", font=title); setc(ws, "A2", "Narrative generated by python/03_insights.py from the analysis results (snapshot values; see KPI Summary for live formulas).", font=sub)
header(ws, 4, ["Question", "Finding", "Recommendation"]); widths(ws, [34, 90, 60])
for k, x in enumerate(QA, 5):
    for j, key in enumerate(["q", "a", "action"], 1):
        c = ws.cell(k, j, x[key]); c.font = bold if j == 1 else base; c.alignment = Alignment(wrap_text=True, vertical="top"); c.border = box
    ws.row_dimensions[k].height = 118

# ============================================================ README
ws = wb.create_sheet("README", 0); ws.sheet_view.showGridLines = False; ws.sheet_properties.tabColor = DARK; widths(ws, [26, 100])
setc(ws, "A1", "SmartChain - Supply Chain Analytics Workbook", font=title)
rows = [("Purpose", "Excel analysis layer of the SmartChain project: KPIs, supplier scorecard, warehouse, transport, trend, forecast, reorder list."),
        ("How it works", "Data_* sheets hold the CSV data plus helper formula columns. Report sheets use COUNTIFS / SUMIFS / AVERAGEIFS / INDEX-MATCH over them, so editing data or the blue assumptions recalculates everything."),
        ("Editable inputs", "Blue bold cells on yellow: carrying cost %, delay penalty %, months of history (KPI Summary); scorecard weights (Supplier Scorecard)."),
        ("Static (Python) outputs", "Demand Forecast values (blue), Reorder List and Business Answers are pasted from Python results."),
        ("PivotTables", "Data_Orders, Data_Shipments, Data_PO and Data_Inventory are tidy tables - Insert > PivotTable on any of them (e.g. revenue by month x category, delays by carrier x mode). openpyxl cannot author PivotTables, so none are pre-built."),
        ("Data note", "All data is synthetic. Time span Jan 2025 - Nov 2026; as-of date 30 Nov 2026.")]
for k, (a, b) in enumerate(rows, 3):
    setc(ws, f"A{k}", a, font=bold); c = setc(ws, f"B{k}", b); c.alignment = Alignment(wrap_text=True, vertical="top"); ws.row_dimensions[k].height = 44
order = ["README","KPI Summary","Supplier Scorecard","Warehouse Utilisation","Transport & Delivery","Monthly Trend","Demand Forecast","Reorder List","Business Answers","Data_Orders","Data_Shipments","Data_PO","Data_Inventory","Data_Warehouses"]
wb._sheets = [wb[n] for n in order]
for w_ in wb.worksheets:
    if not w_.title.startswith("Data_"): w_.sheet_view.showGridLines = False
from openpyxl.worksheet.properties import PageSetupProperties
for w_ in wb.worksheets:
    if not w_.title.startswith("Data_"):
        w_.page_setup.orientation = "landscape"; w_.page_setup.fitToWidth = 1; w_.page_setup.fitToHeight = 0
        w_.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
wb.active = 1
os.makedirs(f"{B}/excel", exist_ok=True); wb.save(f"{B}/excel/SmartChain_Analytics_Report.xlsx"); print("saved")
