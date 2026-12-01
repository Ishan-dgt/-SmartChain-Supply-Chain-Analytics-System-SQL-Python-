# %% [markdown]
# # SmartChain - Supply Chain Analytics
# **Scope:** 23 months of synthetic data (Jan 2025 - Nov 2026) for a fictional global retailer
# with 8 warehouses, 40 suppliers, 120 SKUs and 800 customers.
#
# **Sections:** 1) Load & clean  2) KPIs  3) Business questions  4) Reorder engine  5) Demand forecast  6) Cost-saving levers
#
# *All money figures are USD. Assumptions are listed in the cell where they are used.*

# %% Setup
import pandas as pd, numpy as np, json, os, warnings
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, seaborn as sns
from sklearn.linear_model import Ridge
warnings.filterwarnings("ignore")
sns.set_theme(style="whitegrid", palette="deep"); plt.rcParams["figure.dpi"] = 110
try: BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
except NameError: BASE = ".."   # notebook: run from /python
D, IMG, OUTD = f"{BASE}/data", f"{BASE}/images", f"{BASE}/outputs"
os.makedirs(IMG, exist_ok=True); os.makedirs(OUTD, exist_ok=True)
ASOF = pd.Timestamp("2026-11-30")
R = {}  # results store (saved to JSON for the Excel/README builders)

# %% [markdown]
# ## 1. Load & clean

# %% Load
rd = lambda n, dates=(): pd.read_csv(f"{D}/{n}.csv", parse_dates=list(dates))
sup = rd("suppliers"); prod = rd("products"); cust = rd("customers"); wh = rd("warehouses")
inv = rd("inventory"); po = rd("purchase_orders", ["po_date","approval_date","expected_date","received_date"])
so = rd("sales_orders", ["order_ts","order_date","ship_date"]); shp = rd("shipments", ["ship_date","promised_date","delivered_date"])
tc = rd("transportation_costs"); dl = rd("delivery_records", ["delivered_date"]); mv = rd("stock_movements", ["movement_date"])

# data-quality checks
dq = {t: int(d.isna().sum().sum()) for t, d in dict(suppliers=sup, products=prod, customers=cust, warehouses=wh, inventory=inv).items()}
print("Nulls in master tables:", dq)
print("Duplicate keys:", {n: int(d[k].duplicated().sum()) for n, d, k in [("orders",so,"order_id"),("shipments",shp,"shipment_id"),("POs",po,"po_id")]})
print("Expected nulls (by design): cancel_reason on non-cancelled, delivered_date on in-transit, received_date on open POs")
so["month"] = so.order_date.dt.to_period("M").dt.to_timestamp()
prod_i = prod.set_index("product_id"); so = so.merge(prod[["product_id","product_name","category","unit_cost"]], on="product_id")
so["cogs"] = so.fulfilled_qty * so.unit_cost
sh = shp.merge(tc[["shipment_id","total_cost_usd"]], on="shipment_id").merge(so[["order_id","order_ts","order_value","quantity","fulfilled_qty","product_id","category"]], on="order_id") \
        .merge(dl[["shipment_id","damaged_flag","customer_rating","delay_days"]], on="shipment_id", how="left")
sh["delivery_days"] = (sh.delivered_date - sh.order_ts.dt.normalize()).dt.days
inv = inv.merge(prod[["product_id","product_name","category","unit_cost","supplier_id"]], on="product_id")
inv["stock_value"] = inv.stock_on_hand * inv.unit_cost

# %% [markdown]
# ## 2. KPIs
# **Assumptions:** carrying cost 20%/yr of inventory value; delay penalty (credits, refunds, expedite) = 4% of delayed order value;
# warehouse operating cost = monthly cost x 23 months; inventory turnover = annualised COGS / inventory value at cost (snapshot).

# %% KPIs
CARRY, PENALTY, MONTHS = .20, .04, 23
years = MONTHS / 12
delivered = sh[sh.shipment_status.isin(["On Time", "Delayed"])]
placed = so[so.order_status != "Processing"]
proc_cost = (po[po.po_status == "Received"].eval("qty_received*unit_cost_po")).sum()
trans_cost = tc.total_cost_usd.sum()
wh_cost = wh.operating_cost_monthly_usd.sum() * MONTHS
inv_value = inv.stock_value.sum()
carry_cost = inv_value * CARRY * years
total_cost = proc_cost + trans_cost + wh_cost + carry_cost
cogs = so.cogs.sum()
d_ok = delivered.merge(so[["order_id"]], on="order_id")
perfect = delivered[(delivered.shipment_status == "On Time") & (delivered.fulfilled_qty == delivered.quantity) & (delivered.damaged_flag == 0)]
whu = inv.groupby("warehouse_id").stock_on_hand.sum().reset_index().merge(wh, on="warehouse_id")
whu["utilization"] = whu.stock_on_hand / whu.capacity_units
po_r = po[po.po_status == "Received"].copy(); po_r["cycle"] = (po_r.received_date - po_r.po_date).dt.days
K = dict(
    total_supply_chain_cost=total_cost, procurement_cost=proc_cost, transportation_cost=trans_cost, warehousing_cost=wh_cost, inventory_carrying_cost=carry_cost,
    revenue_delivered=float(so[so.order_status.isin(["Delivered","In Transit"])].eval("fulfilled_qty*unit_price*(1-discount_pct)").sum()),
    inventory_value=inv_value,
    inventory_turnover=(cogs / years) / inv_value,
    order_fulfillment_rate=(placed[(placed.order_status != "Cancelled")].eval("fulfilled_qty==quantity").sum()) / len(placed),
    unit_fill_rate=so[so.order_status != "Cancelled"].fulfilled_qty.sum() / so.quantity.sum(),
    on_time_delivery_rate=(delivered.shipment_status == "On Time").mean(),
    avg_delivery_days=delivered.delivery_days.mean(),
    avg_order_to_ship_days=so[so.order_status.isin(["Delivered","In Transit"])].processing_days.mean(),
    stockout_rate_orders=placed.stockout_flag.mean(),
    stockout_rate_inventory=(inv.stock_on_hand == 0).mean(),
    warehouse_utilization=whu.stock_on_hand.sum() / whu.capacity_units.sum(),
    po_cycle_time_days=po_r.cycle.mean(),
    perfect_order_rate=len(perfect) / len(placed[placed.order_status != "Cancelled"]),
    cancellation_rate=(so.order_status == "Cancelled").mean(),
    total_orders=len(so), total_shipments=len(shp), total_pos=len(po),
)
R["kpi"] = K
for k_, v in K.items(): print(f"{k_:28s} {v:,.3f}")

# %% [markdown]
# ## 3. Business questions

# %% Q1 stockouts
q1 = so[so.stockout_flag == 1].groupby(["product_id","product_name","category"]).agg(stockout_orders=("order_id","count"), lost_units=("quantity", "sum")).reset_index()
tot_o = so.groupby("product_id").size().rename("orders"); q1 = q1.merge(tot_o, on="product_id"); q1["stockout_rate"] = q1.stockout_orders / q1.orders
q1 = q1[q1.orders >= 20].sort_values("stockout_rate", ascending=False).head(10)
zero = inv[inv.stock_on_hand == 0].groupby("product_id").size().rename("warehouses_at_zero"); q1 = q1.merge(zero, on="product_id", how="left").fillna({"warehouses_at_zero": 0})
R["q1"] = q1.round(3).to_dict("records"); print(q1[["product_name","stockout_rate","stockout_orders","warehouses_at_zero"]])
fig, ax = plt.subplots(figsize=(8, 4.5)); sns.barplot(data=q1, y="product_name", x="stockout_rate", color="#d1495b", ax=ax)
ax.set_title("Q1 - Top 10 SKUs by stockout rate"); ax.set_xlabel("Share of orders hit by a stockout"); ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1)); ax.set_ylabel("")
plt.tight_layout(); plt.savefig(f"{IMG}/q1_stockouts.png"); plt.close()

# %% Q2 supplier scorecard
p = po[po.po_status == "Received"].merge(prod[["product_id"]], on="product_id")
p["delay"] = (p.received_date - p.expected_date).dt.days.clip(lower=0); p["on_time"] = (p.delay == 0)
sc = p.groupby("supplier_id").agg(pos=("po_id","count"), on_time_rate=("on_time","mean"), avg_delay_days=("delay","mean"),
        qty_ordered=("qty_ordered","sum"), qty_received=("qty_received","sum"), defects=("defect_qty","sum")).reset_index()
sc["fill_rate"] = sc.qty_received / sc.qty_ordered; sc["defect_rate"] = sc.defects / sc.qty_received
sc = sc.merge(sup[["supplier_id","supplier_name","country","promised_lead_time_days"]], on="supplier_id")
sc["lead_adherence"] = (1 - sc.avg_delay_days / sc.promised_lead_time_days).clip(0, 1)
# score = 40% on-time + 30% quality + 20% fill rate + 10% lead-time adherence
sc["score"] = 100 * (.40 * sc.on_time_rate + .30 * (1 - sc.defect_rate * 10).clip(0, 1) + .20 * sc.fill_rate + .10 * sc.lead_adherence)
sc["tier"] = pd.cut(sc.score, [0, 70, 85, 101], labels=["At Risk", "Acceptable", "Preferred"])
sc = sc.sort_values("score"); R["supplier_scores"] = sc.round(3).assign(tier=sc.tier.astype(str)).to_dict("records")
worst = sc.sort_values("avg_delay_days", ascending=False).head(10); R["q2"] = worst.round(3).assign(tier=worst.tier.astype(str)).to_dict("records")
print(worst[["supplier_name","country","on_time_rate","avg_delay_days","score"]].head(5)); print(sc.tier.value_counts())
fig, ax = plt.subplots(figsize=(8, 4.5)); w5 = sc.head(12)
sns.barplot(data=w5, y="supplier_name", x="score", hue="tier", dodge=False, palette={"At Risk":"#d1495b","Acceptable":"#edae49","Preferred":"#00798c"}, ax=ax)
ax.set_title("Q2 - Lowest-scoring suppliers (0-100)"); ax.set_ylabel(""); plt.tight_layout(); plt.savefig(f"{IMG}/q2_suppliers.png"); plt.close()

# %% Q3 warehouses at capacity
whu["status"] = pd.cut(whu.utilization, [0, .75, .90, 5], labels=["Healthy", "Watch", "Critical"])
R["q3"] = whu[["warehouse_id","warehouse_name","region","stock_on_hand","capacity_units","utilization","status"]].round(3).assign(status=whu.status.astype(str)).to_dict("records")
whp = so[so.order_status != "Cancelled"].groupby("warehouse_id").processing_days.mean().rename("avg_processing_days"); whu = whu.merge(whp, on="warehouse_id")
print(whu[["warehouse_name","utilization","status","avg_processing_days"]])
fig, ax = plt.subplots(figsize=(8, 4.2)); cols = whu.status.map({"Healthy":"#00798c","Watch":"#edae49","Critical":"#d1495b"})
ax.bar(whu.warehouse_name, whu.utilization, color=cols); ax.axhline(.9, ls="--", c="k", lw=1); ax.text(7.4, .91, "90% threshold", ha="right", fontsize=8)
ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1)); ax.set_title("Q3 - Warehouse utilisation"); plt.xticks(rotation=30, ha="right"); plt.tight_layout(); plt.savefig(f"{IMG}/q3_warehouses.png"); plt.close()

# %% Q4 fulfilment time
ok = so[so.order_status.isin(["Delivered", "In Transit"])]
q4 = dict(avg_order_to_ship_days=ok.processing_days.mean(), avg_order_to_delivery_days=delivered.delivery_days.mean(),
          stockout_order_ship_days=ok[ok.stockout_flag == 1].processing_days.mean(), normal_order_ship_days=ok[ok.stockout_flag == 0].processing_days.mean())
q4_wh = ok.groupby("warehouse_id").processing_days.mean().round(2).to_dict(); R["q4"] = q4; R["q4_wh"] = q4_wh; print(q4)

# %% Q5 transportation cost by mode
sh["cost_per_kg"] = sh.total_cost_usd / sh.weight_kg.replace(0, np.nan)
sh["cost_per_unit"] = sh.total_cost_usd / sh.units_shipped.replace(0, np.nan)
q5 = sh.groupby("transport_mode").agg(shipments=("shipment_id","count"), total_cost=("total_cost_usd","sum"), avg_cost=("total_cost_usd","mean"),
        weight=("weight_kg","sum"), avg_days=("delivery_days","mean"), otd=("shipment_status", lambda s: (s=="On Time").sum() / max(1, s.isin(["On Time","Delayed"]).sum()))).reset_index().sort_values("avg_cost", ascending=False)
q5["cost_per_kg"] = q5.total_cost / q5.weight   # weighted (matches SQL)
R["q5"] = q5.round(3).to_dict("records"); print(q5)
fig, axs = plt.subplots(1, 2, figsize=(10, 4)); sns.barplot(data=q5, x="transport_mode", y="avg_cost", color="#00798c", ax=axs[0]); axs[0].set_title("Avg cost per shipment ($)"); axs[0].set_xlabel("")
sns.barplot(data=q5, x="transport_mode", y="otd", color="#edae49", ax=axs[1]); axs[1].set_title("On-time delivery rate"); axs[1].set_xlabel(""); axs[1].yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1))
fig.suptitle("Q5 - Transport mode economics"); plt.tight_layout(); plt.savefig(f"{IMG}/q5_transport.png"); plt.close()
car = delivered.groupby("carrier").agg(shipments=("shipment_id","count"), otd=("shipment_status", lambda s: (s=="On Time").mean())).reset_index().sort_values("otd"); R["carriers"] = car.round(3).to_dict("records")
causes = delivered[delivered.shipment_status == "Delayed"].groupby("delay_reason").agg(shipments=("shipment_id","count"), avg_days_late=("delay_days","mean")).reset_index().sort_values("shipments", ascending=False)
R["delay_causes"] = causes.round(2).to_dict("records"); print(causes)
fig, ax = plt.subplots(figsize=(8, 4)); sns.barplot(data=causes, y="delay_reason", x="shipments", color="#d1495b", ax=ax); ax.set_title("Delivery delays by root cause"); ax.set_ylabel(""); plt.tight_layout(); plt.savefig(f"{IMG}/delay_causes.png"); plt.close()

# %% Q6 inventory turnover by product
dem = so.groupby("product_id").agg(cogs=("cogs","sum")).reset_index(); iv = inv.groupby("product_id").stock_value.sum().reset_index()
q6 = dem.merge(iv, on="product_id").merge(prod[["product_id","product_name","category"]], on="product_id")
q6["turnover"] = (q6.cogs / years) / q6.stock_value.replace(0, np.nan); q6["days_of_inventory"] = 365 / q6.turnover
q6 = q6.replace([np.inf], np.nan).dropna(subset=["turnover"]).sort_values("turnover", ascending=False)
R["q6_top"] = q6.head(10).round(2).to_dict("records"); R["q6_bottom"] = q6.tail(10).round(2).to_dict("records"); print(q6.head(5)[["product_name","turnover"]]); print(q6.tail(3)[["product_name","turnover"]])
cat_t = q6.groupby("category").agg(cogs=("cogs","sum"), sv=("stock_value","sum")).assign(turnover=lambda d: d.cogs / years / d.sv).reset_index(); R["turnover_by_category"] = cat_t.round(2).to_dict("records")

# %% Q7 financial losses
over = inv[inv.stock_on_hand > inv.max_stock_level].copy(); over["excess_units"] = over.stock_on_hand - over.max_stock_level; over["excess_value"] = over.excess_units * over.unit_cost
excess_val = over.excess_value.sum(); excess_cost = excess_val * CARRY * years
late_orders = delivered[delivered.shipment_status == "Delayed"]; delay_loss = late_orders.order_value.sum() * PENALTY
lost_rev = (so[so.order_status != "Cancelled"].eval("(quantity-fulfilled_qty)*unit_price*(1-discount_pct)").sum() + so[(so.order_status == "Cancelled") & (so.cancel_reason == "Out of Stock")].order_value.sum())
q7 = dict(delayed_shipments=len(late_orders), delayed_order_value=late_orders.order_value.sum(), delay_penalty_cost=delay_loss, excess_inventory_units=int(over.excess_units.sum()),
          excess_inventory_value=excess_val, excess_carrying_cost=excess_cost, stockout_lost_revenue=lost_rev, inventory_rows_overstocked=len(over))
R["q7"] = q7; print({k: round(v) for k, v in q7.items()})

# %% Q8 reorder engine
rec = so[so.order_ts >= ASOF - pd.Timedelta(days=90)]
add90 = rec.groupby(["product_id","warehouse_id"]).quantity.sum().div(90).rename("avg_daily_demand")
wk = so[so.order_ts >= ASOF - pd.Timedelta(days=180)].set_index("order_ts").groupby(["product_id","warehouse_id"]).quantity.resample("W").sum()
sd = (wk.groupby(level=[0, 1]).std() / np.sqrt(7)).rename("sigma_daily")
rp = inv.merge(add90.reset_index(), on=["product_id","warehouse_id"], how="left").merge(sd.reset_index(), on=["product_id","warehouse_id"], how="left").fillna({"avg_daily_demand": 0, "sigma_daily": 0})
sl = p.groupby("supplier_id").delay.mean().rename("avg_supplier_delay"); rp = rp.merge(sl.reset_index(), on="supplier_id", how="left").fillna({"avg_supplier_delay": 0})
rp = rp.merge(sup[["supplier_id","supplier_name","promised_lead_time_days"]], on="supplier_id")
rp["lead_time"] = rp.promised_lead_time_days + rp.avg_supplier_delay
Z = 1.65  # 95% service level
rp["calc_safety_stock"] = np.ceil(Z * rp.sigma_daily * np.sqrt(rp.lead_time)); rp["calc_reorder_point"] = np.ceil(rp.avg_daily_demand * rp.lead_time + rp.calc_safety_stock)
open_po = po[po.po_status == "In Transit"].groupby(["product_id","warehouse_id"]).qty_ordered.sum().rename("open_po_qty")
rp = rp.merge(open_po.reset_index(), on=["product_id","warehouse_id"], how="left").fillna({"open_po_qty": 0})
rp["inventory_position"] = rp.stock_on_hand + rp.open_po_qty
rp["target_level"] = rp.calc_reorder_point + rp.avg_daily_demand * 30
rp["reorder_qty"] = np.where(rp.inventory_position < rp.calc_reorder_point, np.ceil(rp.target_level - rp.inventory_position), 0).astype(int)
rp["reorder_cost"] = rp.reorder_qty * rp.unit_cost
rp["days_of_cover"] = np.where(rp.avg_daily_demand > 0, rp.stock_on_hand / rp.avg_daily_demand, np.nan)
rp["priority"] = np.select([rp.stock_on_hand == 0, rp.days_of_cover < rp.lead_time * .5], ["P1 - Stocked out", "P2 - Below half lead time"], "P3 - Below reorder point")
need = rp[rp.reorder_qty > 0].sort_values(["priority","days_of_cover"])
cols8 = ["inventory_id","product_id","product_name","warehouse_id","supplier_name","stock_on_hand","open_po_qty","avg_daily_demand","lead_time","calc_safety_stock","calc_reorder_point","reorder_qty","reorder_cost","days_of_cover","priority"]
need[cols8].round(2).to_csv(f"{OUTD}/reorder_recommendations.csv", index=False); rp.round(2).to_csv(f"{OUTD}/reorder_engine_all.csv", index=False)
R["q8_summary"] = dict(lines_to_reorder=len(need), total_units=int(need.reorder_qty.sum()), total_cost=float(need.reorder_cost.sum()), p1=int((need.priority == "P1 - Stocked out").sum()), p2=int((need.priority == "P2 - Below half lead time").sum()))
R["q8_top"] = need[cols8].round(2).head(15).to_dict("records"); print(R["q8_summary"])

# %% [markdown]
# ## 5. Demand forecasting
# Model: Ridge regression on log(units) with a linear trend + month-of-year dummies, per category.
# Validated with a 3-month hold-out (Sep-Nov 2026) against a seasonal-naive baseline (same month last year x trailing YoY growth).

# %% Forecast
mon = so[so.order_status != "Cancelled"].groupby(["month","category"]).quantity.sum().unstack(fill_value=0)
mon = mon.loc[:"2026-11-01"]; idx = mon.index
def feats(dates, t0):
    t = np.array([(d.year - 2025) * 12 + d.month - 1 for d in dates]) - t0
    X = np.zeros((len(dates), 13)); X[:, 0] = t
    for i, d in enumerate(dates): X[i, d.month] = 1
    return X
def fit_predict(y, train_idx, pred_idx, alpha=1.0):
    m = Ridge(alpha=alpha).fit(feats(train_idx, 0), np.log1p(y.loc[train_idx].values)); return np.expm1(m.predict(feats(pred_idx, 0))).clip(0)
def seasonal_naive(y, pred_idx, train_idx):
    last = y.loc[train_idx]; g = last.iloc[-6:].sum() / max(1, last.iloc[-18:-12].sum()) if len(last) >= 18 else 1
    return np.array([y.get(d - pd.DateOffset(years=1), np.nan) for d in pred_idx]) * np.clip(g, .7, 1.5)
tr, te = idx[idx < "2026-09-01"], idx[idx >= "2026-09-01"]
bt = []
for c in mon.columns:
    pr_m = fit_predict(mon[c], tr, te); pr_n = seasonal_naive(mon[c], te, tr); act = mon.loc[te, c].values
    bt.append(dict(category=c, mape_ridge=np.mean(np.abs(pr_m - act) / np.maximum(act, 1)), mape_naive=np.nanmean(np.abs(pr_n - act) / np.maximum(act, 1))))
bt = pd.DataFrame(bt); tot_act = mon.loc[te].sum(axis=1).values
tot_pred = sum(fit_predict(mon[c], tr, te) for c in mon.columns)
bt_total = dict(mape_total=float(np.mean(np.abs(tot_pred - tot_act) / tot_act)), mape_category_avg=float(bt.mape_ridge.mean()), mape_naive_avg=float(bt.mape_naive.mean()))
R["backtest"] = bt.round(3).to_dict("records"); R["backtest_total"] = bt_total; print(bt.round(3)); print(bt_total)
fut = pd.date_range("2026-12-01", periods=3, freq="MS")
fc = pd.DataFrame({c: fit_predict(mon[c], idx, fut) for c in mon.columns}, index=fut).round(0)
fc["TOTAL"] = fc.sum(axis=1); R["forecast_category"] = {str(k.date()): v for k, v in fc.T.round(0).to_dict().items()}
hist_tot = mon.sum(axis=1); R["monthly_units"] = {str(k.date()): float(v) for k, v in hist_tot.items()}
R["monthly_units_cat"] = {str(k.date()): {c: float(v) for c, v in r.items()} for k, r in mon.iterrows()}
# SKU-level: category forecast x trailing 6-month share
last6 = so[(so.month >= "2026-06-01") & (so.order_status != "Cancelled")].groupby(["category","product_id","product_name"]).quantity.sum().reset_index()
last6["share"] = last6.quantity / last6.groupby("category").quantity.transform("sum")
for d in fut: last6[f"fc_{d:%Y_%m}"] = last6.apply(lambda r: r.share * fc.loc[d, r.category], axis=1)
last6["fc_3m_units"] = last6[[c for c in last6 if c.startswith("fc_")]].sum(axis=1)
stock = inv.groupby("product_id").stock_on_hand.sum().rename("stock_on_hand"); last6 = last6.merge(stock.reset_index(), on="product_id", how="left").fillna({"stock_on_hand": 0})
last6["projected_gap_units"] = (last6.fc_3m_units - last6.stock_on_hand).clip(lower=0).round(0)
last6 = last6.merge(prod[["product_id","unit_cost"]], on="product_id"); last6["gap_cost"] = last6.projected_gap_units * last6.unit_cost
last6.sort_values("fc_3m_units", ascending=False).round(1).to_csv(f"{OUTD}/sku_forecast_next_3_months.csv", index=False)
R["sku_forecast_top"] = last6.sort_values("fc_3m_units", ascending=False).head(15).round(1).to_dict("records")
R["forecast_gap"] = dict(units=float(last6.projected_gap_units.sum()), cost=float(last6.gap_cost.sum()))
fig, ax = plt.subplots(figsize=(9, 4.2)); ax.plot(hist_tot.index, hist_tot.values, marker="o", label="Actual"); ax.plot(fc.index, fc.TOTAL, marker="o", ls="--", c="#d1495b", label="Forecast")
ax.set_title("Q9 - Monthly units demanded: actual vs 3-month forecast"); ax.legend(); plt.tight_layout(); plt.savefig(f"{IMG}/q9_forecast.png"); plt.close()
heat = mon.div(mon.mean()).T; fig, ax = plt.subplots(figsize=(10, 4)); sns.heatmap(heat, cmap="YlOrRd", ax=ax, cbar_kws={"label": "Index vs category average"}); ax.set_xticklabels([d.strftime("%b %y") for d in heat.columns], rotation=45); ax.set_xlabel(""); ax.set_ylabel("")
ax.set_title("Seasonality heat-map (units, indexed to each category's average)"); plt.tight_layout(); plt.savefig(f"{IMG}/seasonality_heatmap.png"); plt.close()

# %% Trend, mix charts (used in the dashboard preview)
rev = so[so.order_status.isin(["Delivered","In Transit"])].assign(rev=lambda d: d.fulfilled_qty * d.unit_price * (1 - d.discount_pct)).groupby("month").agg(revenue=("rev","sum"), orders=("order_id","count")).reset_index()
R["monthly_revenue"] = {str(r.month.date()): [float(r.revenue), int(r.orders)] for r in rev.itertuples()}
reg = so.merge(cust[["customer_id","region","country"]], on="customer_id"); R["revenue_by_region"] = reg[reg.order_status.isin(["Delivered","In Transit"])].assign(rev=lambda d: d.fulfilled_qty*d.unit_price*(1-d.discount_pct)).groupby("region").rev.sum().round(0).to_dict()
R["order_status_mix"] = so.order_status.value_counts().to_dict(); R["cancel_reasons"] = so[so.order_status == "Cancelled"].cancel_reason.value_counts().to_dict()
inv["status"] = np.select([inv.stock_on_hand == 0, inv.stock_on_hand < inv.reorder_point, inv.stock_on_hand > inv.max_stock_level], ["Stocked out", "Below reorder point", "Overstock"], "Healthy")
R["inventory_status"] = inv.status.value_counts().to_dict(); R["inventory_status_value"] = inv.groupby("status").stock_value.sum().round(0).to_dict()
R["cost_breakdown"] = dict(Procurement=proc_cost, Transportation=trans_cost, Warehousing=wh_cost, Carrying=carry_cost)
R["category_summary"] = so[so.order_status != "Cancelled"].groupby("category").agg(units=("quantity","sum"), orders=("order_id","count")).reset_index().to_dict("records")
R["wh_summary"] = whu[["warehouse_id","warehouse_name","region","stock_on_hand","capacity_units","utilization","status","avg_processing_days"]].round(3).assign(status=whu.status.astype(str)).to_dict("records")
R["mode_delay"] = delivered.groupby("transport_mode").shipment_status.apply(lambda s: (s == "Delayed").mean()).round(3).to_dict()
mdl = delivered.assign(m=delivered.ship_date.dt.to_period("M").dt.to_timestamp()).groupby("m").shipment_status.apply(lambda s: (s == "On Time").mean())
R["otd_trend"] = {str(k.date()): float(v) for k, v in mdl.items()}

# %% [markdown]
# ## 6. Cost-reduction levers (quantified)

# %% Savings
cross = sh.merge(so[["order_id","customer_id"]], on="order_id", suffixes=("","_x")); cross["cust_region"] = cross.customer_id.map(cust.set_index("customer_id").region); cross["wh_region"] = cross.warehouse_id.map(wh.set_index("warehouse_id").region)
cross_ship = cross[cross.cust_region != cross.wh_region]
air_x = cross_ship[cross_ship.transport_mode == "Air"]; sea_x = cross_ship[cross_ship.transport_mode == "Sea"]
air_cpk, sea_cpk = air_x.total_cost_usd.sum() / air_x.weight_kg.sum(), sea_x.total_cost_usd.sum() / sea_x.weight_kg.sum()
shift = .30 * air_x.weight_kg.sum() * (air_cpk - sea_cpk)   # move 30% of cross-region air weight to sea
S = dict(
    reduce_cross_region_fulfilment=cross_ship.total_cost_usd.sum() * .5 * .5,   # route half of the cross-region orders locally -> save ~50% of their freight
    shift_30pct_air_to_sea=float(shift),
    fix_excess_inventory=excess_cost * .6,                                      # liquidate/redistribute 60% of excess
    swap_at_risk_suppliers=float(po[po.supplier_id.isin(sc[sc.tier == "At Risk"].supplier_id)].po_value.sum() * .02),  # 2% of spend (expedite, rework, shortage cost)
    reduce_delay_penalties=delay_loss * .4,
    cut_stockout_revenue_loss=lost_rev * .35 * .30,                             # recover 35% of lost sales at ~30% margin
)
S["total"] = sum(S.values()); R["savings"] = S; R["cross_region_share"] = float(len(cross_ship) / len(cross)); print({k: round(v) for k, v in S.items()})

# %% Executive dashboard preview (static image; Power BI version is built from the same tables)
fig = plt.figure(figsize=(16, 11)); fig.patch.set_facecolor("#f4f6f8"); gs = fig.add_gridspec(4, 6, hspace=.95, wspace=.6)
fig.suptitle("SmartChain - Executive Overview (Python preview)", fontsize=18, weight="bold", x=.02, ha="left")
cards = [("Total SC Cost", f"${K['total_supply_chain_cost']/1e6:.2f}M"), ("On-Time Delivery", f"{K['on_time_delivery_rate']:.1%}"), ("Order Fulfilment", f"{K['order_fulfillment_rate']:.1%}"),
         ("Perfect Order", f"{K['perfect_order_rate']:.1%}"), ("Inventory Turns", f"{K['inventory_turnover']:.1f}x"), ("Stockout Rate", f"{K['stockout_rate_orders']:.1%}")]
for i, (t, v) in enumerate(cards):
    a = fig.add_subplot(gs[0, i]); a.set_facecolor("white"); a.text(.5, .62, v, ha="center", fontsize=20, weight="bold", color="#00798c"); a.text(.5, .18, t, ha="center", fontsize=10, color="#555"); a.set_xticks([]); a.set_yticks([])
a = fig.add_subplot(gs[1:3, :3]); a.plot(rev.month, rev.revenue / 1e3, marker="o", c="#00798c"); a.set_title("Monthly revenue ($K)", loc="left"); a.tick_params(axis="x", rotation=45)
a = fig.add_subplot(gs[1:3, 3:]); a.bar(whu.warehouse_name.str.replace(" DC","").str.replace(" Hub",""), whu.utilization, color=cols); a.axhline(.9, ls="--", c="k", lw=1); a.set_title("Warehouse utilisation", loc="left"); a.tick_params(axis="x", rotation=0, labelsize=8); a.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1))
a = fig.add_subplot(gs[3, :2]); a.pie(list(R["cost_breakdown"].values()), labels=list(R["cost_breakdown"]), autopct="%1.0f%%", textprops={"fontsize": 8}); a.set_title("Cost mix", loc="left", pad=14)
a = fig.add_subplot(gs[3, 2:4]); a.barh(causes.delay_reason[::-1], causes.shipments[::-1], color="#d1495b"); a.set_title("Delay causes", loc="left"); a.tick_params(labelsize=7)
a = fig.add_subplot(gs[3, 4:]); a.plot(hist_tot.index, hist_tot.values, c="#555"); a.plot(fc.index, fc.TOTAL, c="#d1495b", ls="--"); a.set_title("Demand: actual vs forecast", loc="left"); a.tick_params(axis="x", rotation=45, labelsize=7)
plt.savefig(f"{IMG}/dashboard_preview_executive.png", bbox_inches="tight"); plt.close()

# %% Save results
def clean(o):
    if isinstance(o, dict): return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, list): return [clean(v) for v in o]
    if isinstance(o, (np.floating, float)): return None if np.isnan(o) else float(o)
    if isinstance(o, (np.integer,)): return int(o)
    if isinstance(o, pd.Timestamp): return str(o.date())
    return o
json.dump(clean(R), open(f"{OUTD}/results.json", "w"), indent=1); print("saved results.json")
