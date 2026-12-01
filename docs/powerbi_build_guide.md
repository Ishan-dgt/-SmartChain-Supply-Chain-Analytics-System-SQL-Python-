# Power BI Build Guide (SmartChain)

> A `.pbix` file can only be authored in Power BI Desktop, so it is **not included**. This guide gives everything needed to build it in ~2-3 hours. `images/dashboard_preview_executive.png` shows the target look for page 1.

## 1. Connect
Option A (simplest): *Get Data > Text/CSV* for all 11 files in `data/`.
Option B: *Get Data > MySQL database* -> `smartchain` -> tables + `vw_order_fact`, `vw_inventory_status` (see `sql/03_analysis_queries.sql`).
Also import `outputs/sku_forecast_next_3_months.csv`, `outputs/reorder_recommendations.csv`. Apply theme: *View > Themes > Browse* -> `powerbi/SmartChain_theme.json`.

## 2. Model (Model view)
Create a **Date** table: `Date = CALENDAR(DATE(2025,1,1), DATE(2027,2,28))` + Year, Month, MonthNo; mark as date table.
Relationships (one-to-many, single direction unless noted):
`products[product_id]->sales_orders, purchase_orders, inventory, stock_movements` | `suppliers[supplier_id]->products, purchase_orders` | `customers[customer_id]->sales_orders` | `warehouses[warehouse_id]->sales_orders, shipments, inventory, purchase_orders, stock_movements` | `sales_orders[order_id]->shipments` | `shipments[shipment_id]->transportation_costs, delivery_records` | `Date[Date]->sales_orders[order_date], purchase_orders[po_date], shipments[ship_date]` (others inactive, use USERELATIONSHIP).

## 3. DAX measures
```DAX
Total Orders = COUNTROWS(sales_orders)
Revenue = SUMX(FILTER(sales_orders, sales_orders[order_status] IN {"Delivered","In Transit"}), sales_orders[fulfilled_qty]*sales_orders[unit_price]*(1-sales_orders[discount_pct]))
Delivered Shipments = CALCULATE(COUNTROWS(shipments), shipments[shipment_status] IN {"On Time","Delayed"})
On-Time Delivery % = DIVIDE(CALCULATE(COUNTROWS(shipments), shipments[shipment_status]="On Time"), [Delivered Shipments])
Avg Delivery Days = AVERAGEX(FILTER(shipments, NOT ISBLANK(shipments[delivered_date])), DATEDIFF(RELATED(sales_orders[order_date]), shipments[delivered_date], DAY))
Fulfilment Rate % = DIVIDE(CALCULATE(COUNTROWS(sales_orders), sales_orders[order_status]<>"Cancelled", sales_orders[order_status]<>"Processing", sales_orders[fulfilled_qty]=sales_orders[quantity]), CALCULATE(COUNTROWS(sales_orders), sales_orders[order_status]<>"Processing"))
Stockout Rate % = DIVIDE(CALCULATE(SUM(sales_orders[stockout_flag]), sales_orders[order_status]<>"Processing"), CALCULATE(COUNTROWS(sales_orders), sales_orders[order_status]<>"Processing"))
Avg Order-to-Ship Days = CALCULATE(AVERAGE(sales_orders[processing_days]), sales_orders[order_status] IN {"Delivered","In Transit"})
Procurement Cost = SUMX(FILTER(purchase_orders, purchase_orders[po_status]="Received"), purchase_orders[qty_received]*purchase_orders[unit_cost_po])
Transport Cost = SUM(transportation_costs[total_cost_usd])
Warehousing Cost = SUM(warehouses[operating_cost_monthly_usd]) * 23
Inventory Value = SUMX(inventory, inventory[stock_on_hand]*RELATED(products[unit_cost]))
Carrying Cost = [Inventory Value] * 0.20 * 23/12
Total SC Cost = [Procurement Cost] + [Transport Cost] + [Warehousing Cost] + [Carrying Cost]
COGS = SUMX(sales_orders, sales_orders[fulfilled_qty]*RELATED(products[unit_cost]))
Inventory Turnover = DIVIDE([COGS]/(23/12), [Inventory Value])
Warehouse Utilisation % = DIVIDE(SUM(inventory[stock_on_hand]), SUM(warehouses[capacity_units]))
PO Cycle Days = AVERAGEX(FILTER(purchase_orders, purchase_orders[po_status]="Received"), DATEDIFF(purchase_orders[po_date], purchase_orders[received_date], DAY))
Supplier On-Time % = DIVIDE(COUNTROWS(FILTER(purchase_orders, purchase_orders[po_status]="Received" && purchase_orders[received_date]<=purchase_orders[expected_date])), CALCULATE(COUNTROWS(purchase_orders), purchase_orders[po_status]="Received"))
Defect Rate % = DIVIDE(SUM(purchase_orders[defect_qty]), SUM(purchase_orders[qty_received]))
Fill Rate % = DIVIDE(CALCULATE(SUM(purchase_orders[qty_received]), purchase_orders[po_status]="Received"), CALCULATE(SUM(purchase_orders[qty_ordered]), purchase_orders[po_status]="Received"))
Supplier Score = 100*(0.4*[Supplier On-Time %] + 0.3*MAX(0,1-[Defect Rate %]*10) + 0.2*[Fill Rate %] + 0.1*1)   -- simplified: lead-time adherence term set to 1; see Excel for full version
Perfect Order % = DIVIDE(COUNTROWS(FILTER(shipments, shipments[shipment_status]="On Time" && RELATED(sales_orders[fulfilled_qty])=RELATED(sales_orders[quantity]) )), CALCULATE(COUNTROWS(sales_orders), sales_orders[order_status]<>"Cancelled", sales_orders[order_status]<>"Processing"))
Delay Penalty = CALCULATE(SUMX(shipments, RELATED(sales_orders[order_value])), shipments[shipment_status]="Delayed") * 0.04
Stock Status = SWITCH(TRUE(), inventory[stock_on_hand]=0,"Stocked out", inventory[stock_on_hand]<inventory[reorder_point],"Below reorder point", inventory[stock_on_hand]>inventory[max_stock_level],"Overstock","Healthy")   -- calculated column
```
Notes: `Perfect Order %` here omits the damage check (needs `delivery_records`); add `&& RELATED(delivery_records[damaged_flag])=0` via a calculated column on shipments. Measures are untested in Power BI - compare each against `outputs/results.json` / the Excel KPI Summary and fix any drift.
For **row-level security** (optional): role `Region Manager` with filter `customers[region] = "Europe"` etc.

## 4. Pages
| # | Page | Visuals |
|---|---|---|
| 1 | Executive Overview | 6 KPI cards (Total SC Cost, OTD %, Fulfilment %, Perfect Order %, Turnover, Stockout %), revenue line by month, cost-mix donut, warehouse utilisation bar, delay-cause bar, region slicer + date slicer |
| 2 | Inventory & Stock | Stock-status donut (`vw_inventory_status`), table with conditional formatting on days of cover, top-10 stockout SKUs bar, excess-value bar, category slicer |
| 3 | Supplier Performance | Scorecard table (on-time, defect, fill, score; background colour rules: <70 red, 70-85 amber, >85 green), scatter on-time vs defect (size = PO value), country map |
| 4 | Warehouse Operations | Utilisation gauge per warehouse, processing-days bar, delay % by warehouse, map using lat/long, stock IN vs OUT by month (`stock_movements`) |
| 5 | Order Fulfilment | Order-status funnel/stacked bar, cancellation reasons bar, fulfilment % trend, segment & region slicers |
| 6 | Transportation | Cost per shipment by mode, on-time % by carrier, delay-cause bar, freight cost trend, shipment map (customer lat/long, bubble = delays) |
| 7 | Demand Forecast | Actual vs forecast line (Date + `forecast` table from Python CSV), seasonality matrix (category x month, colour scale), top-15 SKU forecast table with projected gap |

Design tips: 16:9 canvas, theme colours only, KPI cards top row, one slicer panel on the left, sync slicers across pages, bookmark a "reset filters" button, tooltips pages for SKU details. Take screenshots into `images/` once built.
