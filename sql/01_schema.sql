-- SmartChain | MySQL 8.0 schema
-- Run:  mysql -u root -p < sql/01_schema.sql
DROP DATABASE IF EXISTS smartchain;
CREATE DATABASE smartchain CHARACTER SET utf8mb4;
USE smartchain;

CREATE TABLE suppliers (
  supplier_id VARCHAR(10) PRIMARY KEY,
  supplier_name VARCHAR(80) NOT NULL,
  country VARCHAR(40) NOT NULL,
  promised_lead_time_days INT NOT NULL,
  payment_terms_days INT,
  iso_certified ENUM('Yes','No'),
  registration_date DATE,
  contact_email VARCHAR(100)
) ENGINE=InnoDB;

CREATE TABLE products (
  product_id VARCHAR(10) PRIMARY KEY,
  product_name VARCHAR(80) NOT NULL,
  category VARCHAR(40) NOT NULL,
  unit_cost DECIMAL(10,2) NOT NULL,
  unit_price DECIMAL(10,2) NOT NULL,
  unit_weight_kg DECIMAL(8,2),
  sku VARCHAR(20) UNIQUE,
  supplier_id VARCHAR(10) NOT NULL,
  launch_date DATE,
  FOREIGN KEY (supplier_id) REFERENCES suppliers(supplier_id),
  INDEX idx_prod_cat (category)
) ENGINE=InnoDB;

CREATE TABLE customers (
  customer_id VARCHAR(10) PRIMARY KEY,
  customer_name VARCHAR(60),
  segment ENUM('Consumer','Small Business','Enterprise'),
  city VARCHAR(40), country VARCHAR(5), region VARCHAR(30),
  latitude DECIMAL(8,4), longitude DECIMAL(8,4),
  signup_date DATE
) ENGINE=InnoDB;

CREATE TABLE warehouses (
  warehouse_id VARCHAR(10) PRIMARY KEY,
  warehouse_name VARCHAR(40) NOT NULL,
  city VARCHAR(40), country VARCHAR(5),
  latitude DECIMAL(8,4), longitude DECIMAL(8,4),
  region VARCHAR(30),
  capacity_units INT NOT NULL,
  operating_cost_monthly_usd INT,
  opened_date DATE
) ENGINE=InnoDB;

CREATE TABLE inventory (
  inventory_id VARCHAR(10) PRIMARY KEY,
  product_id VARCHAR(10) NOT NULL,
  warehouse_id VARCHAR(10) NOT NULL,
  stock_on_hand INT NOT NULL,
  min_stock_level INT, reorder_point INT, max_stock_level INT, safety_stock INT,
  last_restock_date DATE, snapshot_date DATE,
  UNIQUE KEY uq_prod_wh (product_id, warehouse_id),
  FOREIGN KEY (product_id) REFERENCES products(product_id),
  FOREIGN KEY (warehouse_id) REFERENCES warehouses(warehouse_id)
) ENGINE=InnoDB;

CREATE TABLE purchase_orders (
  po_id VARCHAR(10) PRIMARY KEY,
  supplier_id VARCHAR(10) NOT NULL,
  product_id VARCHAR(10) NOT NULL,
  warehouse_id VARCHAR(10) NOT NULL,
  po_date DATE NOT NULL, approval_date DATE, expected_date DATE, received_date DATE NULL,
  qty_ordered INT NOT NULL, qty_received INT, defect_qty INT,
  unit_cost_po DECIMAL(10,2), po_value DECIMAL(12,2),
  po_status ENUM('Received','In Transit','Cancelled'),
  FOREIGN KEY (supplier_id) REFERENCES suppliers(supplier_id),
  FOREIGN KEY (product_id) REFERENCES products(product_id),
  FOREIGN KEY (warehouse_id) REFERENCES warehouses(warehouse_id),
  INDEX idx_po_date (po_date), INDEX idx_po_sup (supplier_id)
) ENGINE=InnoDB;

CREATE TABLE sales_orders (
  order_id VARCHAR(12) PRIMARY KEY,
  order_ts DATETIME NOT NULL, order_date DATE NOT NULL,
  customer_id VARCHAR(10) NOT NULL, product_id VARCHAR(10) NOT NULL, warehouse_id VARCHAR(10) NOT NULL,
  quantity INT NOT NULL, fulfilled_qty INT NOT NULL,
  unit_price DECIMAL(10,2), discount_pct DECIMAL(4,2), order_value DECIMAL(12,2),
  order_status ENUM('Delivered','In Transit','Processing','Cancelled'),
  cancel_reason VARCHAR(40) NULL,
  stockout_flag TINYINT(1), processing_days INT, ship_date DATE,
  FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
  FOREIGN KEY (product_id) REFERENCES products(product_id),
  FOREIGN KEY (warehouse_id) REFERENCES warehouses(warehouse_id),
  INDEX idx_so_date (order_date), INDEX idx_so_prod (product_id)
) ENGINE=InnoDB;

CREATE TABLE shipments (
  shipment_id VARCHAR(12) PRIMARY KEY,
  order_id VARCHAR(12) NOT NULL, warehouse_id VARCHAR(10) NOT NULL,
  carrier VARCHAR(30), transport_mode ENUM('Road','Rail','Air','Sea'),
  ship_date DATE, promised_date DATE, delivered_date DATE NULL,
  distance_km DECIMAL(9,1), weight_kg DECIMAL(10,1), units_shipped INT,
  shipment_status ENUM('On Time','Delayed','In Transit'),
  delay_reason VARCHAR(40) NULL,
  FOREIGN KEY (order_id) REFERENCES sales_orders(order_id),
  FOREIGN KEY (warehouse_id) REFERENCES warehouses(warehouse_id),
  INDEX idx_ship_mode (transport_mode)
) ENGINE=InnoDB;

CREATE TABLE transportation_costs (
  shipment_id VARCHAR(12) PRIMARY KEY,
  base_freight_usd DECIMAL(10,2), fuel_surcharge_usd DECIMAL(10,2),
  handling_fee_usd DECIMAL(10,2), insurance_usd DECIMAL(10,2),
  total_cost_usd DECIMAL(10,2), currency CHAR(3),
  FOREIGN KEY (shipment_id) REFERENCES shipments(shipment_id)
) ENGINE=InnoDB;

CREATE TABLE delivery_records (
  delivery_id VARCHAR(12) PRIMARY KEY,
  shipment_id VARCHAR(12) NOT NULL,
  delivered_date DATE, delivery_status ENUM('On Time','Delayed'),
  delay_days INT, damaged_flag TINYINT(1), customer_rating TINYINT, received_by VARCHAR(20),
  FOREIGN KEY (shipment_id) REFERENCES shipments(shipment_id)
) ENGINE=InnoDB;

CREATE TABLE stock_movements (
  movement_id VARCHAR(12) PRIMARY KEY,
  movement_date DATE NOT NULL,
  product_id VARCHAR(10) NOT NULL, warehouse_id VARCHAR(10) NOT NULL,
  movement_type ENUM('IN','OUT') NOT NULL, quantity INT NOT NULL, reference_id VARCHAR(12),
  FOREIGN KEY (product_id) REFERENCES products(product_id),
  FOREIGN KEY (warehouse_id) REFERENCES warehouses(warehouse_id),
  INDEX idx_mv_date (movement_date)
) ENGINE=InnoDB;
