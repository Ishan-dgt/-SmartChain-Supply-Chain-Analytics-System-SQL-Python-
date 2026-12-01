# Data Model

![ER diagram](../images/er_diagram.png)

**Grain & design**
- `sales_orders` is one row per order line (one SKU per order) - simplified from a header/line split to keep the model fresher-friendly.
- `inventory` is a point-in-time snapshot (30 Nov 2026), one row per product x warehouse.
- Star-schema view for BI: facts = `sales_orders`/`shipments`, `purchase_orders`, `inventory`, `stock_movements`; dimensions = `products`, `suppliers`, `customers`, `warehouses`, plus a Date table.

## Data dictionary (key columns)
| Table | Rows | Key columns |
|---|---|---|
| suppliers | 40 | supplier_id (PK), country, promised_lead_time_days, payment_terms_days, iso_certified |
| products | 120 | product_id (PK), category, unit_cost, unit_price, unit_weight_kg, supplier_id (FK) |
| customers | 800 | customer_id (PK), segment, city, region, latitude, longitude |
| warehouses | 8 | warehouse_id (PK), region, capacity_units, operating_cost_monthly_usd |
| inventory | 634 | product_id + warehouse_id (unique), stock_on_hand, min/reorder_point/max/safety_stock |
| purchase_orders | 1,500 | po_id (PK), supplier/product/warehouse FKs, po_date, expected_date, received_date, qty_ordered/received, defect_qty, po_status |
| sales_orders | 6,000 | order_id (PK), customer/product/warehouse FKs, quantity, fulfilled_qty, order_value, order_status, cancel_reason, stockout_flag, processing_days |
| shipments | 5,719 | shipment_id (PK), order_id (FK), carrier, transport_mode, promised/delivered date, shipment_status, delay_reason |
| transportation_costs | 5,719 | shipment_id (PK/FK), base_freight, fuel_surcharge, handling_fee, insurance, total_cost_usd |
| delivery_records | 5,642 | delivery_id (PK), shipment_id (FK), delay_days, damaged_flag, customer_rating |
| stock_movements | 7,179 | movement_id (PK), product/warehouse FKs, movement_type IN/OUT, quantity, reference_id |

**Intentional NULLs:** `cancel_reason` (non-cancelled), `delivered_date` (in transit), `received_date` (open POs), `delay_reason` (on-time).

## Hidden patterns seeded in the data (so the analytics has something to find)
18 chronic-stockout SKUs; 8 weak suppliers; 3 congested warehouses with slow dispatch; Q4 seasonality by category; mild growth trend; sea freight slow and less reliable.
