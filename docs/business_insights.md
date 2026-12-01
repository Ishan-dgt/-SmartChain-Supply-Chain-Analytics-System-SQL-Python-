# SmartChain - Business Insights & Recommendations

## Executive summary
SmartChain processed 6,000 orders, 5,719 shipments and 1,500 purchase orders over 23 months, generating $10,183,953 revenue against a total supply chain cost of $4,011,365. Service is decent on the surface (on-time delivery 83.2%, order fulfilment 92.2%, perfect-order rate 79.9%) but three issues drive most of the pain: (1) a handful of chronically under-stocked SKUs; (2) three over-capacity warehouses that dispatch late; (3) eight under-performing suppliers.

## KPI snapshot

| KPI | Value |
|---|---|
| Total supply chain cost | $4,011,365 |
| Inventory turnover | 6.2x |
| Order fulfilment rate | 92.2% |
| On-time delivery rate | 83.2% |
| Average delivery time | 8.2 days |
| Stockout rate (orders) | 4.4% |
| Warehouse utilisation | 83.2% |
| PO cycle time | 18.4 days |
| Perfect order rate | 79.9% |

## The 10 business questions

### 1. Which products frequently experience stockouts?
A small group of SKUs drives most stockouts. The worst ten run at 18%-34% of orders hit by a shortage versus 2.7% for the rest of the catalogue. Worst three: Blender Basic (34%), Sneakers Plus (27%), Power Bank Pro (26%). Overall 8.5% of product-warehouse positions are at zero stock today.

**Recommendation:** Raise safety stock and shorten replenishment cycles on these ten SKUs first; review whether their supplier lead times are being under-estimated in the ERP.

### 2. Which suppliers have the highest delivery delays?
8 of 37 suppliers score 'At Risk' (<70/100). The three slowest are Falcon Manufacturing (Poland, 6.0 days late on average), Sunrise Partners (5.9 days) and Zenith Industries (5.6 days). These 8 suppliers receive 24% of PO value, and they also average a 6.2% defect rate versus 1.5% for the other suppliers.

**Recommendation:** Put At-Risk suppliers on a corrective-action plan with a 90-day review, dual-source their top SKUs, and build their real (not promised) lead time into reorder points.

### 3. Which warehouses operate at maximum capacity?
Chicago Hub, Dallas Hub, Singapore DC, Mumbai DC are above the 90% threshold. Chicago Hub, Dallas Hub, Mumbai DC are the ones that actually suffer: their delivery-delay rate is 27% versus 9% elsewhere, and order-to-ship averages 2.6 days versus 1.9-2.0 days at the other sites. The remaining critical site is only just over the line. Most spare capacity is at Sydney DC (64%) and Rotterdam DC (70%).

**Recommendation:** Rebalance slow movers and overstock out of the congested hubs (the lowest-utilisation sites have headroom), and add dispatch shifts or overflow space in Chicago, Dallas and Mumbai before the Q4 peak.

### 4. What is the average order fulfilment time?
2.2 days from order to ship and 8.2 days from order to delivery. Orders that hit a stockout wait 4.1 days to ship versus 2.1 for normal orders - almost double.

**Recommendation:** Treat stockouts as a fulfilment-speed problem, not only a lost-sales problem; target order-to-ship under 2 days at every hub.

### 5. Which transportation methods are most expensive?
Air is the most expensive at $393 per shipment ($7.36/kg), then Sea at $132 (cross-region, $2.05/kg), Road $61 and Rail $55. Air carries 22% of shipments but 63% of freight spend. Sea is far cheaper per kg than air on cross-region lanes but slowest (24 days) and least reliable (73% on time).

**Recommendation:** Move non-urgent cross-region replenishment from air to sea and keep air for stockout recovery only.

### 6. Which products have the highest inventory turnover?
Overall turnover is 6.2x a year. Highest by SKU: Ergonomic Chair Basic (243x), Smart Speaker Plus (151x), Snack Hamper Pro (66x). Caution: turns above ~20x here reflect almost no stock on hand, i.e. under-stocking, not excellence. Slowest: Puzzle 1000pc Basic (3.2x), Camping Tent Basic (2.9x), Face Serum Basic (2.5x).

**Recommendation:** Use turnover together with stockout rate: high turns + high stockouts = raise stock; low turns + overstock = cut orders and liquidate.

### 7. How much money is lost to delayed deliveries and excess inventory?
Delays: 946 late shipments carrying $1,753,292 of orders; at an assumed 4% penalty (credits, refunds, expedites) that is $70,132. Excess inventory: 2,766 units above max level worth $108,841 of tied-up capital, costing about $41,722 in carrying cost over the period. Biggest single leak is stockouts: $304,687 of revenue lost to short-shipped or cancelled orders.

**Recommendation:** Prioritise stockout prevention (largest loss), then delay reduction. Penalty and carrying-cost rates are assumptions - replace with finance actuals.

### 8. What products should be reordered?
The demand-driven reorder engine flags 303 product-warehouse lines for replenishment: 35 already stocked out (P1) and 33 with less than half a lead time of cover (P2). Recommended order volume is 21,061 units, about $925,451 at cost. Full list: outputs/reorder_recommendations.csv and the 'Reorder List' sheet.

**Recommendation:** Raise P1/P2 purchase orders this week; stagger the P3 lines. Reorder point = avg daily demand x (promised + observed supplier delay) + 1.65 x demand volatility x sqrt(lead time).

### 9. What is the predicted demand for the next three months?
Forecast units: 2026-12: 10,067, 2027-01: 9,343, 2027-02: 8,408 (November actual: 10,600). Largest category is Home & Kitchen. Hold-out test on Sep-Nov 2026: total-demand error (MAPE) 9.6%, category-level average 25% versus 30% for a seasonal-naive baseline. Against current stock, 14,752 units (~$563,286 at cost) of the 3-month demand is not yet covered.

**Recommendation:** Use the total and large-category forecasts for planning; treat small-category and SKU-level numbers as indicative. With only 23 months of history, retrain monthly and add promotions/price data to improve.

### 10. How can the company reduce overall supply chain costs?
Six levers worth roughly $195,447 (~4.9% of total cost) on the stated assumptions: (1) fulfil more orders in-region - 10% of shipments cross regions today ($53,355); (2) shift 30% of cross-region air freight to sea ($43,016); (3) cut stockout lost sales by a third ($31,992 margin); (4) reduce delay penalties by 40% ($28,053); (5) redistribute/liquidate 60% of excess stock ($25,033); (6) fix At-Risk suppliers ($13,998).

**Recommendation:** Sequence: stockout fix and warehouse rebalancing first (fast, low capital), supplier programme second, freight-mode changes third. Procurement is 71% of total cost, so a 1% price improvement through supplier consolidation is worth $28,334.

## Assumptions & limitations
- All data is synthetic; patterns were seeded deliberately (chronic-stockout SKUs, weak suppliers, congested hubs) so analytics have something to find.
- Carrying cost 20%/yr, delay penalty 4% of order value, 23 months of history; savings estimates are directional, not audited.
- Inventory is a single snapshot (30 Nov 2026), so turnover uses snapshot value rather than a true average.
- Forecast uses 23 months of history: reliable for total demand, noisy for single categories/SKUs.