"""
SmartChain - synthetic data generator
Creates relational CSV tables for a fictional global retailer.
Run:  python python/01_generate_data.py
Reproducible: fixed random seed.
"""
import numpy as np, pandas as pd, os

rng = np.random.default_rng(42)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
os.makedirs(OUT, exist_ok=True)
START, END = pd.Timestamp("2025-01-01"), pd.Timestamp("2026-11-30")
ASOF = END  # "today" for the dataset

def haversine(la1, lo1, la2, lo2):
    la1, lo1, la2, lo2 = map(np.radians, (la1, lo1, la2, lo2))
    a = np.sin((la2-la1)/2)**2 + np.cos(la1)*np.cos(la2)*np.sin((lo2-lo1)/2)**2
    return 6371*2*np.arcsin(np.sqrt(a))

# ---------------------------------------------------------------- reference data
CITIES = {  # region -> (city, country, lat, lon)
 "North America": [("New York","US",40.71,-74.01),("Chicago","US",41.88,-87.63),("Dallas","US",32.78,-96.80),("Los Angeles","US",34.05,-118.24),("Toronto","CA",43.65,-79.38)],
 "Europe": [("London","GB",51.51,-0.13),("Berlin","DE",52.52,13.40),("Paris","FR",48.86,2.35),("Madrid","ES",40.42,-3.70),("Amsterdam","NL",52.37,4.90),("Milan","IT",45.46,9.19)],
 "Asia Pacific": [("Mumbai","IN",19.08,72.88),("Delhi","IN",28.61,77.21),("Bengaluru","IN",12.97,77.59),("Kolkata","IN",22.57,88.36),("Singapore","SG",1.35,103.82),("Tokyo","JP",35.68,139.69),("Sydney","AU",-33.87,151.21)],
 "Latin America": [("Sao Paulo","BR",-23.55,-46.63),("Mexico City","MX",19.43,-99.13),("Buenos Aires","AR",-34.60,-58.38),("Bogota","CO",4.71,-74.07)],
}
REGION_W = {"North America":.32,"Europe":.28,"Asia Pacific":.32,"Latin America":.08}

# ---------------------------------------------------------------- warehouses
wh_rows = [("WH-01","Chicago Hub","Chicago","US",41.88,-87.63,"North America",0.93),
           ("WH-02","Dallas Hub","Dallas","US",32.78,-96.80,"North America",0.97),
           ("WH-03","Rotterdam DC","Rotterdam","NL",51.92,4.48,"Europe",0.71),
           ("WH-04","Frankfurt DC","Frankfurt","DE",50.11,8.68,"Europe",0.84),
           ("WH-05","Singapore DC","Singapore","SG",1.35,103.82,"Asia Pacific",0.88),
           ("WH-06","Mumbai DC","Mumbai","IN",19.08,72.88,"Asia Pacific",0.95),
           ("WH-07","Sydney DC","Sydney","AU",-33.87,151.21,"Asia Pacific",0.62),
           ("WH-08","Sao Paulo DC","Sao Paulo","BR",-23.55,-46.63,"Latin America",0.78)]
wh = pd.DataFrame(wh_rows, columns=["warehouse_id","warehouse_name","city","country","latitude","longitude","region","_util"])

# ---------------------------------------------------------------- suppliers
SUP_COUNTRY = {"China":32,"Vietnam":30,"India":24,"Bangladesh":34,"Taiwan":26,"Turkey":16,"Poland":10,"Germany":9,"Italy":11,"USA":8,"Mexico":9,"Brazil":14}
pre = ["Apex","Global","Prime","Sunrise","Bluewave","Orient","Titan","Everest","Nova","Zenith","Ardent","Pioneer","Meridian","Crest","Vertex","Lotus","Falcon","Summit","Horizon","Atlas"]
suf = ["Manufacturing","Industries","Trading Co.","Supplies","Exports","Components","Logistics Ltd","Goods","Partners","Works"]
ns = 40
names = [f"{pre[i % 20]} {suf[(i // 4 + i) % 10]}" for i in range(ns)]
sup = pd.DataFrame({
  "supplier_id":[f"SUP-{i:03d}" for i in range(1,ns+1)],
  "supplier_name":names,
  "country":rng.choice(list(SUP_COUNTRY),ns),
})
sup["promised_lead_time_days"] = [int(SUP_COUNTRY[c]+rng.integers(-4,6)) for c in sup.country]
sup["payment_terms_days"] = rng.choice([30,45,60,90],ns,p=[.4,.3,.2,.1])
sup["iso_certified"] = rng.choice(["Yes","No"],ns,p=[.7,.3])
sup["registration_date"] = [(pd.Timestamp("2019-01-01")+pd.Timedelta(days=int(d))).date() for d in rng.integers(0,2000,ns)]
sup["contact_email"] = [f"sales@{n.split()[0].lower()}{i}.com" for i,n in enumerate(sup.supplier_name)]
# hidden behaviour (drives PO outcomes; 8 deliberately weak suppliers)
weak = rng.choice(ns,8,replace=False); isweak=np.isin(range(ns),weak)
sup["_p_late"] = np.where(isweak, rng.uniform(.40,.65,ns), rng.uniform(.05,.22,ns))
sup["_mean_delay"] = np.where(isweak, rng.uniform(6,12,ns), rng.uniform(2,5,ns))
sup["_defect"] = np.where(isweak, rng.uniform(.03,.07,ns), rng.uniform(.004,.025,ns))
sup["_fill"] = np.where(isweak, rng.uniform(.85,.94,ns), rng.uniform(.95,1.0,ns))

# ---------------------------------------------------------------- products
CAT = {  # category: (nouns, cost range, markup, kg range)
 "Electronics":(["Headphones","Smart Speaker","Power Bank","Webcam","Smartwatch"],(18,160),(1.3,1.7),(.2,1.5)),
 "Home & Kitchen":(["Air Fryer","Blender","Cookware Set","Vacuum Bottle","Knife Set"],(8,90),(1.4,1.9),(.5,6)),
 "Apparel":(["Jacket","Denim Jeans","Sneakers","T-Shirt Pack","Hoodie"],(6,55),(1.8,2.6),(.2,1.2)),
 "Grocery & Gourmet":(["Coffee Beans","Olive Oil","Protein Bars","Tea Box","Snack Hamper"],(2,22),(1.3,1.6),(.3,3)),
 "Toys & Games":(["Building Blocks","Board Game","RC Car","Puzzle 1000pc","Plush Toy"],(4,45),(1.5,2.1),(.3,3)),
 "Health & Beauty":(["Face Serum","Shampoo","Vitamin Pack","Trimmer","Sunscreen"],(3,40),(1.6,2.4),(.1,1)),
 "Sports & Outdoors":(["Yoga Mat","Dumbbell Set","Camping Tent","Cycling Helmet","Water Bottle"],(5,120),(1.4,1.9),(.3,12)),
 "Office Supplies":(["Notebook Pack","Ergonomic Chair","Desk Lamp","Printer Paper","Stapler Set"],(2,110),(1.3,1.8),(.2,10)),
}
rows=[]; n=1
for cat,(nouns,cr,mk,kg) in CAT.items():
    for noun in nouns:
        for tier in ["Basic","Plus","Pro"]:
            cost=round(rng.uniform(*cr)*{"Basic":.8,"Plus":1,"Pro":1.3}[tier],2)
            rows.append((f"PRD-{n:04d}",f"{noun} {tier}",cat,cost,round(cost*rng.uniform(*mk),2),round(rng.uniform(*kg),2),f"SKU{100000+n*37}"))
            n+=1
prod=pd.DataFrame(rows,columns=["product_id","product_name","category","unit_cost","unit_price","unit_weight_kg","sku"])
prod["supplier_id"]=rng.choice(sup.supplier_id,len(prod))
prod["launch_date"]=[(pd.Timestamp("2022-01-01")+pd.Timedelta(days=int(d))).date() for d in rng.integers(0,1000,len(prod))]
prone=np.zeros(len(prod),bool); prone[rng.choice(len(prod),18,replace=False)]=True   # chronic stockout SKUs

# ---------------------------------------------------------------- customers
nc=800
regs=rng.choice(list(REGION_W),nc,p=list(REGION_W.values()))
crow=[]
for i,r in enumerate(regs):
    c=CITIES[r][rng.integers(len(CITIES[r]))]
    crow.append((f"CUS-{i+1:04d}",f"Customer {i+1:04d}",rng.choice(["Consumer","Small Business","Enterprise"],p=[.6,.25,.15]),c[0],c[1],r,c[2],c[3],
                 (pd.Timestamp("2022-01-01")+pd.Timedelta(days=int(rng.integers(0,1400)))).date()))
cust=pd.DataFrame(crow,columns=["customer_id","customer_name","segment","city","country","region","latitude","longitude","signup_date"])

# ---------------------------------------------------------------- sales orders (one SKU per order line)
N=6000
pop=rng.lognormal(0,1.0,len(prod)); pop/=pop.sum()
pidx0=rng.choice(len(prod),N,p=pop)
segw=cust.segment.map({"Enterprise":4,"Small Business":2,"Consumer":1}).values.astype(float); segw/=segw.sum()
cidx0=rng.choice(nc,N,p=segw)
days=pd.date_range(START,END); tmon=((days.year-2025)*12+days.month-1).values
PEAK={"Electronics":{11:1.8,12:1.7,7:1.2},"Home & Kitchen":{11:1.4,12:1.5,3:1.1},"Apparel":{11:1.5,12:1.6,4:1.15,5:1.15},
      "Grocery & Gourmet":{12:1.5,11:1.1},"Toys & Games":{11:1.9,12:2.3},"Health & Beauty":{1:1.2,5:1.1,12:1.3},
      "Sports & Outdoors":{5:1.3,6:1.5,7:1.4},"Office Supplies":{8:1.4,9:1.3,1:1.15}}
odate=np.empty(N,dtype="datetime64[ns]")
cats=prod.category.values[pidx0]
for c in CAT:
    m=cats==c
    w=np.array([PEAK[c].get(mo,1.0) for mo in days.month])*(1+0.015*tmon)*np.where(days.dayofweek>=5,.8,1)
    odate[m]=rng.choice(days.values,m.sum(),p=w/w.sum())
ots=pd.to_datetime(odate)+pd.to_timedelta(rng.integers(8*60,21*60,N),unit="m")
so=pd.DataFrame({"order_ts":ots,"customer_id":cust.customer_id.values[cidx0],"product_id":prod.product_id.values[pidx0]})
so=so.sort_values("order_ts").reset_index(drop=True)
so.insert(0,"order_id",[f"SO-{i:06d}" for i in range(1,N+1)])
pidx=prod.set_index("product_id").index.get_indexer(so.product_id); cidx=cust.set_index("customer_id").index.get_indexer(so.customer_id)
seg=cust.segment.values[cidx]
so["quantity"]=np.where(seg=="Consumer",rng.integers(1,6,N),np.where(seg=="Small Business",rng.integers(3,26,N),rng.integers(20,121,N)))
reg=cust.region.values[cidx]; wid=[]
for r in reg:   # fulfilling warehouse: mostly regional, 12% cross-region rebalancing
    if rng.random()<.12: wid.append(wh.warehouse_id[rng.integers(8)])
    else: wid.append(rng.choice(wh[wh.region==r].warehouse_id.values))
so["warehouse_id"]=wid
disc=rng.choice([0,0,0,.05,.1,.15],N)
so["unit_price"]=prod.unit_price.values[pidx]; so["discount_pct"]=disc
so["order_value"]=np.round(so.quantity*so.unit_price*(1-disc),2)
pr=prone[pidx]
cancel=rng.random(N)<np.where(pr,.10,.035)
reasons=np.where(pr&(rng.random(N)<.6),"Out of Stock",rng.choice(["Customer Request","Payment Failed","Duplicate Order","Delivery Too Slow"],N))
so["cancel_reason"]=np.where(cancel,reasons,None)
stockout=((rng.random(N)<np.where(pr,.22,.025))&~cancel) | (cancel&(reasons=="Out of Stock"))
so["stockout_flag"]=stockout.astype(int)
ful=np.where(stockout&~cancel,np.floor(so.quantity*rng.uniform(.3,.8,N)),so.quantity).astype(int)
so["fulfilled_qty"]=np.where(cancel,0,ful)
util=wh.set_index("warehouse_id")["_util"]
cong=so.warehouse_id.map(util).values>.9
proc=rng.choice([1,2,3],N,p=[.35,.45,.2])+np.where(stockout,rng.integers(1,4,N),0)+np.where(cong&(rng.random(N)<.45),rng.integers(1,3,N),0)
so["processing_days"]=proc
so["ship_date"]=(so.order_ts.dt.normalize()+pd.to_timedelta(proc,unit="D"))

# ---------------------------------------------------------------- shipments, costs, delivery
CARR={"SwiftFreight":.04,"GlobeExpress":.06,"BlueLine Logistics":.08,"OceanLink":.12,"AirPrime":.05,"TransCont":.15}
MODE_M={"Sea":1.6,"Air":.7,"Road":1.0,"Rail":1.2}
RATE={"Road":.12,"Rail":.07,"Air":.85,"Sea":.025}; BASE={"Road":25,"Rail":30,"Air":60,"Sea":90}
whi=wh.set_index("warehouse_id")
sh=[];tc=[];dr=[];status=[]
k=1
for i,r in so.iterrows():
    if r.cancel_reason is not None and not pd.isna(r.cancel_reason): status.append("Cancelled"); continue
    if r.ship_date>ASOF: status.append("Processing"); continue
    w=whi.loc[r.warehouse_id]; c=cust.iloc[cidx[i]]
    dist=float(haversine(w.latitude,w.longitude,c.latitude,c.longitude))+rng.uniform(20,150)
    same=w.region==c.region
    mode=rng.choice(["Road","Rail","Air"],p=[.7,.2,.1]) if same else rng.choice(["Sea","Air"],p=[.55,.45])
    if same and dist>3500: mode=rng.choice(["Air","Road"],p=[.5,.5])
    planned={"Road":dist/600+1,"Rail":dist/450+2,"Air":2+dist/8000*2,"Sea":dist/700+5}[mode]; planned=int(np.ceil(planned))
    carrier=rng.choice(list(CARR)) if mode!="Sea" else rng.choice(["OceanLink","TransCont","GlobeExpress"])
    peak=r.ship_date.month in (11,12)
    p=min(.7,CARR[carrier]*MODE_M[mode]*(1.5 if peak else 1)*(1.2 if not same else 1))
    delay=0;reason=None
    if rng.random()<p:
        delay=int(rng.integers(2,11)) if mode=="Sea" else int(rng.integers(1,6))
        pool=["Weather","Carrier Capacity","Vehicle Breakdown","Address/Recipient Issue"]
        if peak: pool+=["Peak Season Volume"]*3
        if not same: pool+=["Customs Clearance"]*3
        if mode=="Sea": pool+=["Port Congestion"]*3
        reason=rng.choice(pool)
    promised=r.order_ts.normalize()+pd.Timedelta(days=3+planned)   # 3-day dispatch SLA + planned transit
    delivered=r.ship_date+pd.Timedelta(days=planned+delay)
    sid=f"SHP-{k:06d}"; k+=1
    in_transit=delivered>ASOF
    late=(not in_transit) and delivered>promised
    if late and reason is None: reason="Warehouse Dispatch Delay"
    if not late: reason=None
    wt=round(r.fulfilled_qty*prod.unit_weight_kg.values[pidx[i]],1)
    sh.append((sid,r.order_id,r.warehouse_id,carrier,mode,r.ship_date.date(),promised.date(),None if in_transit else delivered.date(),
               round(dist,0),wt,r.fulfilled_qty,"In Transit" if in_transit else ("Delayed" if late else "On Time"),reason))
    base=BASE[mode]+max(0,RATE[mode]*dist*wt/1000); fuel=base*rng.uniform(.05,.12); hand=3.5+1.2*r.fulfilled_qty**.5; ins=r.order_value*.004
    tc.append((sid,round(base,2),round(fuel,2),round(hand,2),round(ins,2),round(base+fuel+hand+ins,2),"USD"))
    if not in_transit:
        dd=(delivered-promised).days
        dmg=rng.random()<{"Sea":.035,"Air":.012,"Road":.018,"Rail":.015}[mode]
        rating=int(np.clip(round(rng.normal(4.5-.45*max(dd,0)-(1.5 if dmg else 0),.6)),1,5))
        dr.append((f"DLV-{len(dr)+1:06d}",sid,delivered.date(),"Delayed" if late else "On Time",max(dd,0),int(dmg),rating,
                   rng.choice(["Customer","Front Desk","Neighbour","Locker"],p=[.7,.15,.05,.1])))
    status.append("In Transit" if in_transit else "Delivered")
so["order_status"]=status
so["order_date"]=so.order_ts.dt.date
shp=pd.DataFrame(sh,columns=["shipment_id","order_id","warehouse_id","carrier","transport_mode","ship_date","promised_date","delivered_date","distance_km","weight_kg","units_shipped","shipment_status","delay_reason"])
tcd=pd.DataFrame(tc,columns=["shipment_id","base_freight_usd","fuel_surcharge_usd","handling_fee_usd","insurance_usd","total_cost_usd","currency"])
dlv=pd.DataFrame(dr,columns=["delivery_id","shipment_id","delivered_date","delivery_status","delay_days","damaged_flag","customer_rating","received_by"])
so["ship_date"]=so.ship_date.dt.date
so_out=so[["order_id","order_ts","order_date","customer_id","product_id","warehouse_id","quantity","fulfilled_qty","unit_price","discount_pct","order_value","order_status","cancel_reason","stockout_flag","processing_days","ship_date"]]

# ---------------------------------------------------------------- inventory snapshot (as of ASOF)
span=(END-START).days+1
g=so.groupby(["product_id","warehouse_id"]).quantity.agg(["sum","count"]).reset_index()
g=g[g["count"]>=3].copy(); g["add"]=g["sum"]/span
g=g.merge(prod[["product_id","supplier_id","unit_cost"]],on="product_id").merge(sup[["supplier_id","promised_lead_time_days"]],on="supplier_id")
g["safety_stock"]=np.maximum(3,np.ceil(g["add"]*np.sqrt(g.promised_lead_time_days)*rng.uniform(1.2,3.5,len(g)))).astype(int)
g["reorder_point"]=np.ceil(g["add"]*g.promised_lead_time_days*rng.uniform(.75,1.15,len(g))+g.safety_stock).astype(int)
g["max_stock"]=np.ceil(g.reorder_point+g["add"]*rng.uniform(30,60,len(g))).astype(int)
g["min_stock"]=g.safety_stock
isprone=g.product_id.map(dict(zip(prod.product_id,prone))).values
u=rng.random(len(g)); cls=np.where(isprone,np.where(u<.55,0,np.where(u<.85,1,2)),np.where(u<.06,0,np.where(u<.18,1,np.where(u<.78,2,3))))
soh=np.where(cls==0,np.floor(g.reorder_point*rng.uniform(0,.35,len(g))*(rng.random(len(g))>.4)),
     np.where(cls==1,g.reorder_point*rng.uniform(.4,.98,len(g)),
     np.where(cls==2,rng.uniform(g.reorder_point,g.max_stock),g.max_stock*rng.uniform(1.25,2.6,len(g))))).astype(int)
g["stock_on_hand"]=soh
g["last_restock_date"]=[(ASOF-pd.Timedelta(days=int(d))).date() for d in rng.integers(2,75,len(g))]
g.insert(0,"inventory_id",[f"INV-{i:04d}" for i in range(1,len(g)+1)]); g["snapshot_date"]=ASOF.date()
inv=g[["inventory_id","product_id","warehouse_id","stock_on_hand","min_stock","reorder_point","max_stock","safety_stock","last_restock_date","snapshot_date"]].rename(columns={"min_stock":"min_stock_level","max_stock":"max_stock_level"})
cap=inv.groupby("warehouse_id").stock_on_hand.sum()
wh["capacity_units"]=[int(round(cap[w]/u_/100)*100) for w,u_ in zip(wh.warehouse_id,wh._util)]
wh["operating_cost_monthly_usd"]=(wh.capacity_units*rng.uniform(.35,.6,8)).round(-2).astype(int)
wh["opened_date"]=[(pd.Timestamp("2018-01-01")+pd.Timedelta(days=int(d))).date() for d in rng.integers(0,1500,8)]

# ---------------------------------------------------------------- purchase orders
NPO=1500
wts=np.where(inv.stock_on_hand<inv.reorder_point,3,1); wts=wts/wts.sum()
pick=rng.choice(len(inv),NPO,p=wts); P=inv.iloc[pick].reset_index(drop=True)
P=P.merge(prod[["product_id","supplier_id","unit_cost"]],on="product_id").merge(sup,on="supplier_id")
P["po_date"]=[START+pd.Timedelta(days=int(d)) for d in rng.integers(0,span-5,len(P))]
P=P.sort_values("po_date").reset_index(drop=True)
add=g.set_index(["product_id","warehouse_id"])["add"]
P["qty_ordered"]=[int(max(40,add[(a,b)]*rng.uniform(40,110))) for a,b in zip(P.product_id,P.warehouse_id)]
P["approval_date"]=P.po_date+pd.to_timedelta(rng.integers(0,4,len(P)),unit="D")
P["expected_date"]=P.approval_date+pd.to_timedelta(P.promised_lead_time_days,unit="D")
late=rng.random(len(P))<P._p_late; dl=np.where(late,np.maximum(1,rng.poisson(P._mean_delay)),0)
P["actual_date"]=P.expected_date+pd.to_timedelta(dl,unit="D")
cp=rng.random(len(P))<.02
P["po_status"]=np.where(cp,"Cancelled",np.where(P.actual_date>ASOF,"In Transit","Received"))
rec=(P.po_status=="Received")
P["received_date"]=P.actual_date.where(rec)
short=rng.random(len(P))>P._fill
P["qty_received"]=np.where(rec,np.where(short,(P.qty_ordered*rng.uniform(.8,.97,len(P))).astype(int),P.qty_ordered),0)
P["defect_qty"]=np.where(rec,rng.binomial(P.qty_received.clip(lower=0),P._defect),0)
P["unit_cost_po"]=np.round(P.unit_cost*rng.uniform(.95,1.05,len(P)),2)
P["po_value"]=np.round(P.qty_ordered*P.unit_cost_po,2)
P.insert(0,"po_id",[f"PO-{i:05d}" for i in range(1,len(P)+1)])
po=P[["po_id","supplier_id","product_id","warehouse_id","po_date","approval_date","expected_date","received_date","qty_ordered","qty_received","defect_qty","unit_cost_po","po_value","po_status"]].copy()
for c in ["po_date","approval_date","expected_date","received_date"]: po[c]=pd.to_datetime(po[c]).dt.date

# ---------------------------------------------------------------- stock movements (IN from POs, OUT from shipments)
mv=[(r.received_date,r.product_id,r.warehouse_id,"IN",int(r.qty_received-r.defect_qty),r.po_id) for r in P[rec].itertuples()]
sm=shp.merge(so[["order_id","product_id"]],on="order_id")
mv+=[(r.ship_date,r.product_id,r.warehouse_id,"OUT",int(r.units_shipped),r.order_id) for r in sm.itertuples()]
mov=pd.DataFrame(mv,columns=["movement_date","product_id","warehouse_id","movement_type","quantity","reference_id"])
mov["movement_date"]=pd.to_datetime(mov.movement_date)
mov=mov.sort_values("movement_date").reset_index(drop=True)
mov.insert(0,"movement_id",[f"MOV-{i:06d}" for i in range(1,len(mov)+1)]); mov["movement_date"]=mov.movement_date.dt.date

# ---------------------------------------------------------------- write
pub=lambda d: d.drop(columns=[c for c in d if c.startswith("_")])
tables={"suppliers":sup,"products":prod,"customers":cust,"warehouses":wh,"inventory":inv,"purchase_orders":po,
        "sales_orders":so_out,"shipments":shp,"transportation_costs":tcd,"delivery_records":dlv,"stock_movements":mov}
tot=0
for n_,d in tables.items():
    pub(d).to_csv(f"{OUT}/{n_}.csv",index=False); print(f"{n_:22s}{len(d):>7,}"); tot+=len(d)
print("TOTAL rows",f"{tot:,}")
# referential integrity checks
assert shp.order_id.isin(so_out.order_id).all() and tcd.shipment_id.isin(shp.shipment_id).all() and dlv.shipment_id.isin(shp.shipment_id).all()
assert po.supplier_id.isin(sup.supplier_id).all() and inv.product_id.isin(prod.product_id).all() and so_out.customer_id.isin(cust.customer_id).all()
assert po.warehouse_id.isin(wh.warehouse_id).all() and so_out.warehouse_id.isin(wh.warehouse_id).all()
print("FK checks passed")
