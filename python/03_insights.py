"""Turns outputs/results.json into plain-English answers to the 10 business questions.
Writes docs/business_insights.md and outputs/insights.json (used by the Excel builder)."""
import json, os, pandas as pd
B = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
R = json.load(open(f"{B}/outputs/results.json")); K = R["kpi"]
so = pd.read_csv(f"{B}/data/sales_orders.csv"); shp = pd.read_csv(f"{B}/data/shipments.csv"); wh = pd.read_csv(f"{B}/data/warehouses.csv")
dd = shp[shp.shipment_status.isin(["On Time", "Delayed"])]
dly = dd.groupby("warehouse_id").shipment_status.apply(lambda s: (s == "Delayed").mean())
crit = [w["warehouse_id"] for w in R["q3"] if w["status"] == "Critical"]
crit_names = [w["warehouse_name"] for w in R["q3"] if w["status"] == "Critical"]
bad_wh = dly[dly > .2].index.tolist(); bad_names = wh.set_index("warehouse_id").loc[bad_wh, "warehouse_name"].tolist()
d_bad, d_ok = dd[dd.warehouse_id.isin(bad_wh)].shipment_status.eq("Delayed").mean(), dd[~dd.warehouse_id.isin(bad_wh)].shipment_status.eq("Delayed").mean()
disp = next(c for c in R["delay_causes"] if c["delay_reason"] == "Warehouse Dispatch Delay"); n_del = sum(c["shipments"] for c in R["delay_causes"])
q1 = R["q1"]; top3 = ", ".join(f"{r['product_name']} ({r['stockout_rate']:.0%})" for r in q1[:3])
top_ids = {r["product_id"] for r in q1}; rest = so[~so.product_id.isin(top_ids)].stockout_flag.mean()
sc = R["supplier_scores"]; risk = [s for s in sc if s["tier"] == "At Risk"]; q2 = R["q2"][:3]
risk_spend = None
po = pd.read_csv(f"{B}/data/purchase_orders.csv"); risk_spend = po[po.supplier_id.isin([s["supplier_id"] for s in risk])].po_value.sum(); share = risk_spend / po.po_value.sum()
risk_def = sum(x["defect_rate"] * x["qty_received"] for x in risk) / sum(x["qty_received"] for x in risk)
ok_sc = [x for x in sc if x["tier"] != "At Risk"]; ok_def = sum(x["defect_rate"] * x["qty_received"] for x in ok_sc) / sum(x["qty_received"] for x in ok_sc)
whs = {w["warehouse_name"]: w for w in R["q3"]}; low = sorted(R["q3"], key=lambda w: w["utilization"])[:2]
slow_ship = sum(w["avg_processing_days"] for w in R["wh_summary"] if w["warehouse_id"] in bad_wh) / len(bad_wh)
fast = [w["avg_processing_days"] for w in R["wh_summary"] if w["warehouse_id"] not in bad_wh]
q5 = {r["transport_mode"]: r for r in R["q5"]}; q4 = R["q4"]; q7 = R["q7"]; S = R["savings"]; g = R["forecast_gap"]
fc = R["forecast_category"]; fm = list(fc); tot = [fc[m]["TOTAL"] for m in fm]
cats = [c for c in fc[fm[0]] if c != "TOTAL"]; top_cat = max(cats, key=lambda c: sum(fc[m][c] for m in fm))
last_actual = list(R["monthly_units"].values())[-1]
q6t = R["q6_top"]; q6b = R["q6_bottom"]; q8 = R["q8_summary"]; bt = R["backtest_total"]
usd = lambda v: f"${v:,.0f}"; pct = lambda v, d=1: f"{v*100:.{d}f}%"

QA = [
 dict(q="1. Which products frequently experience stockouts?",
      a=f"A small group of SKUs drives most stockouts. The worst ten run at {pct(min(r['stockout_rate'] for r in q1),0)}-{pct(max(r['stockout_rate'] for r in q1),0)} of orders hit by a shortage versus {pct(rest)} for the rest of the catalogue. Worst three: {top3}. Overall {pct(K['stockout_rate_inventory'])} of product-warehouse positions are at zero stock today.",
      action="Raise safety stock and shorten replenishment cycles on these ten SKUs first; review whether their supplier lead times are being under-estimated in the ERP."),
 dict(q="2. Which suppliers have the highest delivery delays?",
      a=f"{len(risk)} of {len(sc)} suppliers score 'At Risk' (<70/100). The three slowest are {q2[0]['supplier_name']} ({q2[0]['country']}, {q2[0]['avg_delay_days']:.1f} days late on average), {q2[1]['supplier_name']} ({q2[1]['avg_delay_days']:.1f} days) and {q2[2]['supplier_name']} ({q2[2]['avg_delay_days']:.1f} days). These {len(risk)} suppliers receive {pct(share,0)} of PO value, and they also average a {pct(risk_def)} defect rate versus {pct(ok_def)} for the other suppliers.",
      action="Put At-Risk suppliers on a corrective-action plan with a 90-day review, dual-source their top SKUs, and build their real (not promised) lead time into reorder points."),
 dict(q="3. Which warehouses operate at maximum capacity?",
      a=f"{', '.join(crit_names)} are above the 90% threshold. {', '.join(bad_names)} are the ones that actually suffer: their delivery-delay rate is {pct(d_bad,0)} versus {pct(d_ok,0)} elsewhere, and order-to-ship averages {slow_ship:.1f} days versus {min(fast):.1f}-{max(fast):.1f} days at the other sites. The remaining critical site is only just over the line. Most spare capacity is at {low[0]['warehouse_name']} ({pct(low[0]['utilization'],0)}) and {low[1]['warehouse_name']} ({pct(low[1]['utilization'],0)}).",
      action="Rebalance slow movers and overstock out of the congested hubs (the lowest-utilisation sites have headroom), and add dispatch shifts or overflow space in Chicago, Dallas and Mumbai before the Q4 peak."),
 dict(q="4. What is the average order fulfilment time?",
      a=f"{q4['avg_order_to_ship_days']:.1f} days from order to ship and {K['avg_delivery_days']:.1f} days from order to delivery. Orders that hit a stockout wait {q4['stockout_order_ship_days']:.1f} days to ship versus {q4['normal_order_ship_days']:.1f} for normal orders - almost double.",
      action="Treat stockouts as a fulfilment-speed problem, not only a lost-sales problem; target order-to-ship under 2 days at every hub."),
 dict(q="5. Which transportation methods are most expensive?",
      a=f"Air is the most expensive at {usd(q5['Air']['avg_cost'])} per shipment (${q5['Air']['cost_per_kg']:.2f}/kg), then Sea at {usd(q5['Sea']['avg_cost'])} (cross-region, ${q5['Sea']['cost_per_kg']:.2f}/kg), Road {usd(q5['Road']['avg_cost'])} and Rail {usd(q5['Rail']['avg_cost'])}. Air carries {q5['Air']['shipments']/sum(r['shipments'] for r in R['q5']):.0%} of shipments but {q5['Air']['total_cost']/sum(r['total_cost'] for r in R['q5']):.0%} of freight spend. Sea is far cheaper per kg than air on cross-region lanes but slowest ({q5['Sea']['avg_days']:.0f} days) and least reliable ({pct(q5['Sea']['otd'],0)} on time).",
      action="Move non-urgent cross-region replenishment from air to sea and keep air for stockout recovery only."),
 dict(q="6. Which products have the highest inventory turnover?",
      a=f"Overall turnover is {K['inventory_turnover']:.1f}x a year. Highest by SKU: {', '.join(r['product_name'] + ' (' + format(r['turnover'], '.0f') + 'x)' for r in q6t[:3])}. Caution: turns above ~20x here reflect almost no stock on hand, i.e. under-stocking, not excellence. Slowest: {', '.join(r['product_name'] + ' (' + format(r['turnover'], '.1f') + 'x)' for r in q6b[-3:])}.",
      action="Use turnover together with stockout rate: high turns + high stockouts = raise stock; low turns + overstock = cut orders and liquidate."),
 dict(q="7. How much money is lost to delayed deliveries and excess inventory?",
      a=f"Delays: {q7['delayed_shipments']:,} late shipments carrying {usd(q7['delayed_order_value'])} of orders; at an assumed 4% penalty (credits, refunds, expedites) that is {usd(q7['delay_penalty_cost'])}. Excess inventory: {q7['excess_inventory_units']:,} units above max level worth {usd(q7['excess_inventory_value'])} of tied-up capital, costing about {usd(q7['excess_carrying_cost'])} in carrying cost over the period. Biggest single leak is stockouts: {usd(q7['stockout_lost_revenue'])} of revenue lost to short-shipped or cancelled orders.",
      action="Prioritise stockout prevention (largest loss), then delay reduction. Penalty and carrying-cost rates are assumptions - replace with finance actuals."),
 dict(q="8. What products should be reordered?",
      a=f"The demand-driven reorder engine flags {q8['lines_to_reorder']} product-warehouse lines for replenishment: {q8['p1']} already stocked out (P1) and {q8['p2']} with less than half a lead time of cover (P2). Recommended order volume is {q8['total_units']:,} units, about {usd(q8['total_cost'])} at cost. Full list: outputs/reorder_recommendations.csv and the 'Reorder List' sheet.",
      action="Raise P1/P2 purchase orders this week; stagger the P3 lines. Reorder point = avg daily demand x (promised + observed supplier delay) + 1.65 x demand volatility x sqrt(lead time)."),
 dict(q="9. What is the predicted demand for the next three months?",
      a=f"Forecast units: {', '.join(m[:7] + ': ' + format(t, ',.0f') for m, t in zip(fm, tot))} (November actual: {last_actual:,.0f}). Largest category is {top_cat}. Hold-out test on Sep-Nov 2026: total-demand error (MAPE) {pct(bt['mape_total'])}, category-level average {pct(bt['mape_category_avg'],0)} versus {pct(bt['mape_naive_avg'],0)} for a seasonal-naive baseline. Against current stock, {g['units']:,.0f} units (~{usd(g['cost'])} at cost) of the 3-month demand is not yet covered.",
      action="Use the total and large-category forecasts for planning; treat small-category and SKU-level numbers as indicative. With only 23 months of history, retrain monthly and add promotions/price data to improve."),
 dict(q="10. How can the company reduce overall supply chain costs?",
      a=f"Six levers worth roughly {usd(S['total'])} (~{pct(S['total']/K['total_supply_chain_cost'])} of total cost) on the stated assumptions: (1) fulfil more orders in-region - {pct(R['cross_region_share'],0)} of shipments cross regions today ({usd(S['reduce_cross_region_fulfilment'])}); (2) shift 30% of cross-region air freight to sea ({usd(S['shift_30pct_air_to_sea'])}); (3) cut stockout lost sales by a third ({usd(S['cut_stockout_revenue_loss'])} margin); (4) reduce delay penalties by 40% ({usd(S['reduce_delay_penalties'])}); (5) redistribute/liquidate 60% of excess stock ({usd(S['fix_excess_inventory'])}); (6) fix At-Risk suppliers ({usd(S['swap_at_risk_suppliers'])}).",
      action="Sequence: stockout fix and warehouse rebalancing first (fast, low capital), supplier programme second, freight-mode changes third. Procurement is {0} of total cost, so a 1% price improvement through supplier consolidation is worth {1}.".format(pct(K['procurement_cost']/K['total_supply_chain_cost'],0), usd(K['procurement_cost']*.01))),
]
json.dump(QA, open(f"{B}/outputs/insights.json", "w"), indent=1)

exec_sum = (f"SmartChain processed {K['total_orders']:,} orders, {K['total_shipments']:,} shipments and {K['total_pos']:,} purchase orders over 23 months, generating {usd(K['revenue_delivered'])} revenue against a total supply chain cost of {usd(K['total_supply_chain_cost'])}. "
            f"Service is decent on the surface (on-time delivery {pct(K['on_time_delivery_rate'])}, order fulfilment {pct(K['order_fulfillment_rate'])}, perfect-order rate {pct(K['perfect_order_rate'])}) but three issues drive most of the pain: "
            f"(1) a handful of chronically under-stocked SKUs; (2) three over-capacity warehouses that dispatch late; (3) eight under-performing suppliers.")
md = ["# SmartChain - Business Insights & Recommendations", "", "## Executive summary", exec_sum, "",
      "## KPI snapshot", "", "| KPI | Value |", "|---|---|"]
for lab, v in [("Total supply chain cost", usd(K["total_supply_chain_cost"])), ("Inventory turnover", f"{K['inventory_turnover']:.1f}x"), ("Order fulfilment rate", pct(K["order_fulfillment_rate"])),
               ("On-time delivery rate", pct(K["on_time_delivery_rate"])), ("Average delivery time", f"{K['avg_delivery_days']:.1f} days"), ("Stockout rate (orders)", pct(K["stockout_rate_orders"])),
               ("Warehouse utilisation", pct(K["warehouse_utilization"])), ("PO cycle time", f"{K['po_cycle_time_days']:.1f} days"), ("Perfect order rate", pct(K["perfect_order_rate"]))]:
    md.append(f"| {lab} | {v} |")
md += ["", "## The 10 business questions", ""]
for x in QA: md += [f"### {x['q']}", x["a"], "", f"**Recommendation:** {x['action']}", ""]
md += ["## Assumptions & limitations", "- All data is synthetic; patterns were seeded deliberately (chronic-stockout SKUs, weak suppliers, congested hubs) so analytics have something to find.",
       "- Carrying cost 20%/yr, delay penalty 4% of order value, 23 months of history; savings estimates are directional, not audited.",
       "- Inventory is a single snapshot (30 Nov 2026), so turnover uses snapshot value rather than a true average.",
       "- Forecast uses 23 months of history: reliable for total demand, noisy for single categories/SKUs."]
open(f"{B}/docs/business_insights.md", "w").write("\n".join(md)); print("\n".join(md)[:3500])
