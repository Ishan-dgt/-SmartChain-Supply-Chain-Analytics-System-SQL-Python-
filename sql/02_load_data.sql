-- Load CSVs into MySQL. Run from the project root:
--   mysql --local-infile=1 -u root -p smartchain < sql/02_load_data.sql
-- (server must allow it:  SET GLOBAL local_infile=1;)
USE smartchain;
SET FOREIGN_KEY_CHECKS=0;

LOAD DATA LOCAL INFILE 'data/suppliers.csv' INTO TABLE suppliers
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES
  (supplier_id, supplier_name, country, promised_lead_time_days, payment_terms_days, iso_certified, registration_date, contact_email);

LOAD DATA LOCAL INFILE 'data/products.csv' INTO TABLE products
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES
  (product_id, product_name, category, unit_cost, unit_price, unit_weight_kg, sku, supplier_id, launch_date);

LOAD DATA LOCAL INFILE 'data/customers.csv' INTO TABLE customers
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES
  (customer_id, customer_name, segment, city, country, region, latitude, longitude, signup_date);

LOAD DATA LOCAL INFILE 'data/warehouses.csv' INTO TABLE warehouses
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES
  (warehouse_id, warehouse_name, city, country, latitude, longitude, region, capacity_units, operating_cost_monthly_usd, opened_date);

LOAD DATA LOCAL INFILE 'data/inventory.csv' INTO TABLE inventory
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES
  (inventory_id, product_id, warehouse_id, stock_on_hand, min_stock_level, reorder_point, max_stock_level, safety_stock, last_restock_date, snapshot_date);

LOAD DATA LOCAL INFILE 'data/purchase_orders.csv' INTO TABLE purchase_orders
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES
  (po_id, supplier_id, product_id, warehouse_id, po_date, approval_date, expected_date, @received_date, qty_ordered, qty_received, defect_qty, unit_cost_po, po_value, po_status)
  SET received_date=NULLIF(@received_date,'');

LOAD DATA LOCAL INFILE 'data/sales_orders.csv' INTO TABLE sales_orders
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES
  (order_id, order_ts, order_date, customer_id, product_id, warehouse_id, quantity, fulfilled_qty, unit_price, discount_pct, order_value, order_status, @cancel_reason, stockout_flag, processing_days, ship_date)
  SET cancel_reason=NULLIF(@cancel_reason,'');

LOAD DATA LOCAL INFILE 'data/shipments.csv' INTO TABLE shipments
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES
  (shipment_id, order_id, warehouse_id, carrier, transport_mode, ship_date, promised_date, @delivered_date, distance_km, weight_kg, units_shipped, shipment_status, @delay_reason)
  SET delivered_date=NULLIF(@delivered_date,''), delay_reason=NULLIF(@delay_reason,'');

LOAD DATA LOCAL INFILE 'data/transportation_costs.csv' INTO TABLE transportation_costs
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES
  (shipment_id, base_freight_usd, fuel_surcharge_usd, handling_fee_usd, insurance_usd, total_cost_usd, currency);

LOAD DATA LOCAL INFILE 'data/delivery_records.csv' INTO TABLE delivery_records
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES
  (delivery_id, shipment_id, delivered_date, delivery_status, delay_days, damaged_flag, customer_rating, received_by);

LOAD DATA LOCAL INFILE 'data/stock_movements.csv' INTO TABLE stock_movements
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"' LINES TERMINATED BY '\n' IGNORE 1 LINES
  (movement_id, movement_date, product_id, warehouse_id, movement_type, quantity, reference_id);

SET FOREIGN_KEY_CHECKS=1;

-- Row-count check
SELECT 'suppliers' t,COUNT(*) n FROM suppliers UNION ALL SELECT 'products',COUNT(*) FROM products UNION ALL SELECT 'sales_orders',COUNT(*) FROM sales_orders UNION ALL SELECT 'shipments',COUNT(*) FROM shipments;