-- SmartChain | Analytical queries (MySQL 8.0)
-- Techniques used: joins, subqueries, CTEs, window functions (RANK, LAG, SUM OVER, AVG OVER, NTILE).
-- Dataset "as-of" date = 2026-11-30.  Assumptions: carrying cost 20%/yr, 23 months of history, delay penalty 4% of order value.
USE smartchain;

-- =====================================================================================
-- PART A - KPIs
-- =====================================================================================

-- A1. On-time delivery rate, average delivery time
SELECT COUNT(*)                                                    AS delivered_shipments,
       ROUND(100 * AVG(CASE WHEN s.shipment_status = 'On Time' THEN 1 ELSE 0 END), 1) AS on_time_delivery_pct,
       ROUND(AVG(DATEDIFF(s.delivered_date, o.order_date)), 2)      AS avg_order_to_delivery_days
FROM shipments s
JOIN sales_orders o ON o.order_id = s.order_id
WHERE s.shipment_status IN ('On Time', 'Delayed');

-- A2. Order fulfilment rate (orders shipped complete / orders placed) and stockout rate
SELECT ROUND(100.0 * SUM(CASE WHEN order_status <> 'Cancelled' AND fulfilled_qty = quantity THEN 1 ELSE 0 END) / COUNT(*), 1) AS fulfilment_rate_pct,
       ROUND(100 * AVG(stockout_flag), 2)                                                                              AS stockout_rate_pct,
       ROUND(100 * AVG(order_status = 'Cancelled'), 2)                                                                 AS cancellation_rate_pct
FROM sales_orders
WHERE order_status <> 'Processing';

-- A3. Perfect order rate = on time AND in full AND undamaged (denominator: non-cancelled orders)
SELECT ROUND(100 * SUM(CASE WHEN s.shipment_status = 'On Time' AND o.fulfilled_qty = o.quantity AND d.damaged_flag = 0 THEN 1 ELSE 0 END)
             / (SELECT COUNT(*) FROM sales_orders WHERE order_status NOT IN ('Cancelled', 'Processing')), 1) AS perfect_order_pct
FROM shipments s
JOIN sales_orders o     ON o.order_id = s.order_id
JOIN delivery_records d ON d.shipment_id = s.shipment_id;

-- A4. Purchase order cycle time
SELECT ROUND(AVG(DATEDIFF(received_date, po_date)), 1) AS avg_po_cycle_days
FROM purchase_orders
WHERE po_status = 'Received';

-- A5. Total supply chain cost = procurement + transportation + warehousing + inventory carrying
WITH proc AS (SELECT SUM(qty_received * unit_cost_po) AS v FROM purchase_orders WHERE po_status = 'Received'),
     trans AS (SELECT SUM(total_cost_usd) AS v FROM transportation_costs),
     whs AS (SELECT SUM(operating_cost_monthly_usd) * 23 AS v FROM warehouses),
     carry AS (SELECT SUM(i.stock_on_hand * p.unit_cost) * 0.20 * 23 / 12 AS v FROM inventory i JOIN products p USING (product_id))
SELECT ROUND(proc.v) AS procurement, ROUND(trans.v) AS transportation, ROUND(whs.v) AS warehousing, ROUND(carry.v) AS inventory_carrying,
       ROUND(proc.v + trans.v + whs.v + carry.v) AS total_supply_chain_cost
FROM proc, trans, whs, carry;

-- =====================================================================================
-- PART B - THE 10 BUSINESS QUESTIONS
-- =====================================================================================

-- Q1. Which products frequently experience stockouts?
SELECT p.product_id, p.product_name, p.category,
       COUNT(*)                                        AS orders,
       SUM(o.stockout_flag)                            AS stockout_orders,
       ROUND(100.0 * SUM(o.stockout_flag) / COUNT(*), 1) AS stockout_rate_pct,
       (SELECT COUNT(*) FROM inventory i WHERE i.product_id = p.product_id AND i.stock_on_hand = 0) AS warehouses_at_zero_stock
FROM sales_orders o
JOIN products p ON p.product_id = o.product_id
GROUP BY p.product_id, p.product_name, p.category
HAVING COUNT(*) >= 20
ORDER BY stockout_rate_pct DESC
LIMIT 10;

-- Q2. Which suppliers have the highest delivery delays?  (CTE + RANK window)
WITH po_delay AS (
    SELECT supplier_id,
           DATEDIFF(received_date, expected_date) AS days_late
    FROM purchase_orders
    WHERE po_status = 'Received'
)
SELECT RANK() OVER (ORDER BY AVG(CASE WHEN d.days_late > 0 THEN d.days_late ELSE 0 END) DESC) AS delay_rank,
       s.supplier_id, s.supplier_name, s.country,
       COUNT(*)                                                         AS pos_received,
       ROUND(100 * AVG(CASE WHEN d.days_late > 0 THEN 1 ELSE 0 END), 1) AS late_po_pct,
       ROUND(AVG(CASE WHEN d.days_late > 0 THEN d.days_late ELSE 0 END), 2) AS avg_days_late
FROM po_delay d
JOIN suppliers s ON s.supplier_id = d.supplier_id
GROUP BY s.supplier_id, s.supplier_name, s.country
ORDER BY delay_rank
LIMIT 10;

-- Q2b. Supplier performance score (40% on-time, 30% quality, 20% fill rate, 10% lead-time adherence) + quartile (NTILE)
WITH agg AS (
    SELECT po.supplier_id, s.supplier_name, s.promised_lead_time_days AS lead,
           AVG(CASE WHEN po.received_date <= po.expected_date THEN 1 ELSE 0 END)                     AS on_time,
           SUM(po.defect_qty) * 1.0 / SUM(po.qty_received)                                                  AS defect_rate,
           SUM(po.qty_received) * 1.0 / SUM(po.qty_ordered)                                                 AS fill_rate,
           AVG(CASE WHEN DATEDIFF(po.received_date, po.expected_date) > 0 THEN DATEDIFF(po.received_date, po.expected_date) ELSE 0 END) AS avg_delay
    FROM purchase_orders po JOIN suppliers s USING (supplier_id)
    WHERE po.po_status = 'Received'
    GROUP BY po.supplier_id, s.supplier_name, s.promised_lead_time_days
), scored AS (
    SELECT *, 100 * (0.40 * on_time
                   + 0.30 * (CASE WHEN 1 - defect_rate * 10 < 0 THEN 0 ELSE 1 - defect_rate * 10 END)
                   + 0.20 * fill_rate
                   + 0.10 * (CASE WHEN 1 - avg_delay / lead < 0 THEN 0 ELSE 1 - avg_delay / lead END)) AS score
    FROM agg
)
SELECT supplier_id, supplier_name, ROUND(on_time * 100, 1) AS on_time_pct, ROUND(defect_rate * 100, 2) AS defect_pct,
       ROUND(fill_rate * 100, 1) AS fill_pct, ROUND(score, 1) AS score,
       CASE WHEN score >= 85 THEN 'Preferred' WHEN score >= 70 THEN 'Acceptable' ELSE 'At Risk' END AS tier,
       NTILE(4) OVER (ORDER BY score DESC) AS score_quartile
FROM scored
ORDER BY score;

-- Q3. Which warehouses operate at (or near) maximum capacity?
SELECT w.warehouse_id, w.warehouse_name, w.region,
       SUM(i.stock_on_hand) AS units_stored, w.capacity_units,
       ROUND(100.0 * SUM(i.stock_on_hand) / w.capacity_units, 1) AS utilisation_pct,
       CASE WHEN SUM(i.stock_on_hand) / w.capacity_units > 0.90 THEN 'Critical'
            WHEN SUM(i.stock_on_hand) / w.capacity_units > 0.75 THEN 'Watch' ELSE 'Healthy' END AS status,
       (SELECT ROUND(AVG(processing_days), 2) FROM sales_orders o WHERE o.warehouse_id = w.warehouse_id AND o.order_status <> 'Cancelled') AS avg_order_processing_days
FROM warehouses w
JOIN inventory i ON i.warehouse_id = w.warehouse_id
GROUP BY w.warehouse_id, w.warehouse_name, w.region, w.capacity_units
ORDER BY utilisation_pct DESC;

-- Q3b. Do over-utilised warehouses ship late?  (delay rate by warehouse)
SELECT s.warehouse_id, w.warehouse_name,
       COUNT(*) AS shipments,
       ROUND(100 * AVG(CASE WHEN s.shipment_status = 'Delayed' THEN 1 ELSE 0 END), 1) AS delayed_pct
FROM shipments s JOIN warehouses w USING (warehouse_id)
WHERE s.shipment_status IN ('On Time', 'Delayed')
GROUP BY s.warehouse_id, w.warehouse_name
ORDER BY delayed_pct DESC;

-- Q4. Average order fulfilment time (order -> ship, order -> delivery), split by stockout vs normal orders
SELECT CASE WHEN o.stockout_flag = 1 THEN 'Stockout order' ELSE 'Normal order' END AS order_type,
       COUNT(*)                                       AS orders,
       ROUND(AVG(o.processing_days), 2)               AS avg_order_to_ship_days,
       ROUND(AVG(DATEDIFF(s.delivered_date, o.order_date)), 2) AS avg_order_to_delivery_days
FROM sales_orders o
LEFT JOIN shipments s ON s.order_id = o.order_id AND s.delivered_date IS NOT NULL
WHERE o.order_status IN ('Delivered', 'In Transit')
GROUP BY o.stockout_flag;

-- Q5. Which transportation methods are most expensive?
SELECT s.transport_mode,
       COUNT(*)                                          AS shipments,
       ROUND(SUM(t.total_cost_usd))                       AS total_cost,
       ROUND(AVG(t.total_cost_usd), 2)                    AS avg_cost_per_shipment,
       ROUND(SUM(t.total_cost_usd) * 1.0 / SUM(s.weight_kg), 2) AS cost_per_kg,
       ROUND(100 * AVG(CASE WHEN s.shipment_status = 'On Time' THEN 1 ELSE 0 END), 1) AS on_time_pct
FROM shipments s
JOIN transportation_costs t USING (shipment_id)
WHERE s.shipment_status IN ('On Time', 'Delayed')
GROUP BY s.transport_mode
ORDER BY avg_cost_per_shipment DESC;

-- Q6. Which products have the highest inventory turnover?  (annualised COGS / inventory value at cost)
WITH cogs AS (
    SELECT product_id, SUM(fulfilled_qty * p.unit_cost) AS cogs
    FROM sales_orders o JOIN products p USING (product_id)
    GROUP BY product_id
), stock AS (
    SELECT product_id, SUM(stock_on_hand * p.unit_cost) AS stock_value
    FROM inventory i JOIN products p USING (product_id)
    GROUP BY product_id
)
SELECT p.product_name, p.category,
       ROUND(c.cogs / (23.0 / 12) / st.stock_value, 1) AS turnover_x,
       ROUND(365 / (c.cogs / (23.0 / 12) / st.stock_value), 1) AS days_of_inventory,
       RANK() OVER (ORDER BY c.cogs / st.stock_value DESC) AS turnover_rank
FROM cogs c
JOIN stock st USING (product_id)
JOIN products p USING (product_id)
WHERE st.stock_value > 0
ORDER BY turnover_rank
LIMIT 10;

-- Q7. How much money is lost to delayed deliveries and excess inventory?
SELECT 'Delay penalties (4% of delayed order value)' AS loss_type,
       ROUND(0.04 * SUM(o.order_value)) AS usd
FROM shipments s JOIN sales_orders o USING (order_id)
WHERE s.shipment_status = 'Delayed'
UNION ALL
SELECT 'Excess inventory carrying cost (20%/yr x 23 months)',
       ROUND(SUM((i.stock_on_hand - i.max_stock_level) * p.unit_cost) * 0.20 * 23 / 12)
FROM inventory i JOIN products p USING (product_id)
WHERE i.stock_on_hand > i.max_stock_level
UNION ALL
SELECT 'Capital tied up in excess stock (one-off, not a P&L loss)',
       ROUND(SUM((i.stock_on_hand - i.max_stock_level) * p.unit_cost))
FROM inventory i JOIN products p USING (product_id)
WHERE i.stock_on_hand > i.max_stock_level
UNION ALL
SELECT 'Lost revenue from stockouts (short-shipped + out-of-stock cancellations)',
       ROUND(SUM(CASE WHEN order_status <> 'Cancelled' THEN (quantity - fulfilled_qty) * unit_price * (1 - discount_pct)
                      WHEN cancel_reason = 'Out of Stock' THEN order_value ELSE 0 END))
FROM sales_orders;

-- Q8. What products should be reordered?  (static ERP reorder point; Python notebook recomputes a demand-driven ROP)
SELECT i.warehouse_id, p.product_id, p.product_name, sp.supplier_name,
       i.stock_on_hand, i.reorder_point, i.max_stock_level,
       COALESCE(op.open_po_qty, 0)                                            AS open_po_qty,
       GREATEST(i.max_stock_level - i.stock_on_hand - COALESCE(op.open_po_qty, 0), 0) AS suggested_order_qty,
       RANK() OVER (PARTITION BY i.warehouse_id ORDER BY i.stock_on_hand / i.reorder_point ASC) AS urgency_rank_in_warehouse
FROM inventory i
JOIN products p   ON p.product_id = i.product_id
JOIN suppliers sp ON sp.supplier_id = p.supplier_id
LEFT JOIN (SELECT product_id, warehouse_id, SUM(qty_ordered) AS open_po_qty
           FROM purchase_orders WHERE po_status = 'In Transit' GROUP BY product_id, warehouse_id) op
       ON op.product_id = i.product_id AND op.warehouse_id = i.warehouse_id
WHERE i.stock_on_hand + COALESCE(op.open_po_qty, 0) <= i.reorder_point
ORDER BY i.warehouse_id, urgency_rank_in_warehouse
LIMIT 50;

-- Q9. Demand trend inputs for the forecast: monthly units, 3-month moving average, MoM growth (window functions)
WITH monthly AS (
    SELECT DATE_FORMAT(order_date, '%Y-%m') AS ym, SUM(quantity) AS units
    FROM sales_orders
    WHERE order_status <> 'Cancelled'
    GROUP BY DATE_FORMAT(order_date, '%Y-%m')
)
SELECT ym, units,
       ROUND(AVG(units) OVER (ORDER BY ym ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 0) AS moving_avg_3m,
       ROUND(100.0 * (units - LAG(units) OVER (ORDER BY ym)) / LAG(units) OVER (ORDER BY ym), 1) AS mom_growth_pct,
       SUM(units) OVER (ORDER BY ym) AS cumulative_units
FROM monthly
ORDER BY ym;

-- Q9b. Seasonality index by category and calendar month (month avg / category avg)
WITH m AS (
    SELECT p.category, MONTH(o.order_date) AS mth, SUM(o.quantity) AS units
    FROM sales_orders o JOIN products p USING (product_id)
    WHERE o.order_status <> 'Cancelled'
    GROUP BY p.category, MONTH(o.order_date)
)
SELECT category, mth, units,
       ROUND(units * 1.0 / AVG(units) OVER (PARTITION BY category), 2) AS seasonal_index
FROM m
ORDER BY category, mth;

-- Q10. Cost-reduction opportunities
-- 10a. Cross-region fulfilment: orders shipped from a warehouse outside the customer's region
SELECT CASE WHEN w.region = c.region THEN 'Same-region' ELSE 'Cross-region' END AS fulfilment_type,
       COUNT(*)                                  AS shipments,
       ROUND(AVG(t.total_cost_usd), 2)           AS avg_freight_cost,
       ROUND(SUM(t.total_cost_usd))              AS total_freight_cost,
       ROUND(100 * AVG(CASE WHEN s.shipment_status = 'Delayed' THEN 1 ELSE 0 END), 1) AS delayed_pct
FROM shipments s
JOIN sales_orders o         ON o.order_id = s.order_id
JOIN customers c            ON c.customer_id = o.customer_id
JOIN warehouses w           ON w.warehouse_id = s.warehouse_id
JOIN transportation_costs t ON t.shipment_id = s.shipment_id
GROUP BY fulfilment_type;

-- 10b. Delay root causes
SELECT delay_reason, COUNT(*) AS shipments,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_of_delays
FROM shipments
WHERE shipment_status = 'Delayed'
GROUP BY delay_reason
ORDER BY shipments DESC;

-- 10c. Overstocked SKUs ranked by capital tied up
SELECT p.product_name, i.warehouse_id, i.stock_on_hand, i.max_stock_level,
       (i.stock_on_hand - i.max_stock_level) AS excess_units,
       ROUND((i.stock_on_hand - i.max_stock_level) * p.unit_cost, 0) AS excess_value
FROM inventory i JOIN products p USING (product_id)
WHERE i.stock_on_hand > i.max_stock_level
ORDER BY excess_value DESC
LIMIT 15;

-- =====================================================================================
-- PART C - Reporting views (connect Power BI to these)
-- =====================================================================================
CREATE OR REPLACE VIEW vw_order_fact AS
SELECT o.order_id, o.order_date, o.customer_id, c.region AS customer_region, c.country AS customer_country, c.segment,
       o.product_id, p.category, o.warehouse_id, o.quantity, o.fulfilled_qty, o.order_value, o.order_status, o.cancel_reason,
       o.stockout_flag, o.processing_days,
       s.shipment_id, s.carrier, s.transport_mode, s.shipment_status, s.delay_reason, s.promised_date, s.delivered_date,
       DATEDIFF(s.delivered_date, o.order_date) AS delivery_days,
       t.total_cost_usd AS freight_cost,
       d.damaged_flag, d.customer_rating
FROM sales_orders o
JOIN customers c ON c.customer_id = o.customer_id
JOIN products p  ON p.product_id = o.product_id
LEFT JOIN shipments s            ON s.order_id = o.order_id
LEFT JOIN transportation_costs t ON t.shipment_id = s.shipment_id
LEFT JOIN delivery_records d     ON d.shipment_id = s.shipment_id;

CREATE OR REPLACE VIEW vw_inventory_status AS
SELECT i.*, p.product_name, p.category, p.unit_cost, i.stock_on_hand * p.unit_cost AS stock_value,
       CASE WHEN i.stock_on_hand = 0 THEN 'Stocked out'
            WHEN i.stock_on_hand < i.reorder_point THEN 'Below reorder point'
            WHEN i.stock_on_hand > i.max_stock_level THEN 'Overstock' ELSE 'Healthy' END AS stock_status
FROM inventory i JOIN products p USING (product_id);
