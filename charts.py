"""Render the three README charts into docs/img/. Run: .venv\\Scripts\\python charts.py (needs matplotlib)."""
import duckdb, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pathlib import Path
OUT = Path("docs/img"); OUT.mkdir(parents=True, exist_ok=True)
con=duckdb.connect("olist.duckdb", read_only=True)
con.execute("""create temp table base as
with r as (select order_id, review_score, row_number() over (partition by order_id order by review_answer_timestamp desc) rn from order_reviews),
i as (select order_id, count(*) n_items, count(distinct seller_id) n_sellers from order_items group by 1)
select o.*, r.review_score, i.n_items, i.n_sellers,
 date_diff('day', cast(order_estimated_delivery_date as date), cast(order_delivered_customer_date as date)) days_late
from orders o left join r on r.order_id=o.order_id and r.rn=1 left join i on i.order_id=o.order_id
where order_status='delivered' and order_delivered_customer_date is not null""")
q=lambda s: con.sql(s).fetchall()
# chart 1
c1=q("""select case when days_late<=0 then 'On time' when days_late<=3 then '1–3 days late' when days_late<=7 then '4–7 days late' else '8+ days late' end b,
 avg((review_score<=2)::int)*100, count(*) from base where review_score is not null group by 1""")
order=['On time','1–3 days late','4–7 days late','8+ days late']
c1=sorted(c1,key=lambda r:order.index(r[0])); 
# chart 2
c2=q("""select days_late>0 late,
 median(date_diff('second',order_purchase_timestamp,order_approved_at)/86400.0),
 median(date_diff('second',order_approved_at,order_delivered_carrier_date)/86400.0),
 median(date_diff('second',order_delivered_carrier_date,order_delivered_customer_date)/86400.0), count(*)
from base where order_approved_at>=order_purchase_timestamp and order_delivered_carrier_date>=order_approved_at and order_delivered_customer_date>=order_delivered_carrier_date group by 1 order by 1"""); 
# chart 3
c3=q("""select case when n_items=1 then 'One item' when n_sellers=1 then 'Several items,\none seller' else 'Several items,\nseveral sellers' end b,
 avg((review_score<=2)::int)*100, count(*) from base where days_late<=0 and review_score is not null and n_items is not null group by 1""")
o3=['One item','Several items,\none seller','Several items,\nseveral sellers']
c3=sorted(c3,key=lambda r:o3.index(r[0])); 

BLUE,ORANGE,INK,INK2,GRID='#257de0','#f47230','#191919','#666666','#e6e6e6'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.edgecolor':GRID,'axes.labelcolor':INK2,'xtick.color':INK2,'ytick.color':INK2,'text.color':INK})
def style(ax):
    for s in ['top','right','left']: ax.spines[s].set_visible(False)
    ax.yaxis.grid(True,color=GRID,lw=0.8); ax.set_axisbelow(True); ax.tick_params(length=0)
def save(fig,name,src):
    fig.text(0.01,-0.08,src,fontsize=8.5,color=INK2,transform=fig.transFigure)
    fig.savefig(OUT / name,dpi=160,bbox_inches='tight',facecolor='white')

def single(data,title,sub,name,src,ylab):
    fig,ax=plt.subplots(figsize=(7.5,4.2))
    labels=[r[0] for r in data]; vals=[r[1] for r in data]
    bars=ax.bar(labels,vals,width=0.55,color=BLUE)
    for b,v,r in zip(bars,vals,data):
        ax.text(b.get_x()+b.get_width()/2,v+1,f"{v:.1f}%",ha='center',va='bottom',fontsize=11,color=INK)
    style(ax); ax.set_ylim(0,max(vals)*1.2); ax.set_ylabel(ylab)
    ax.set_xticks(range(len(labels))); ax.set_xticklabels([f"{l}\n(n={r[2]:,})" for l,r in zip(labels,data)])
    fig.text(0.01,1.06,title,ha='left',fontsize=14,fontweight='bold')
    fig.text(0.01,0.99,sub,ha='left',fontsize=10.5,color=INK2)
    save(fig,name,src)

single(c1,"Bad reviews rise steeply with every extra day late",
 "Share of 1–2 star reviews, delivered orders, by days after the promised date",
 "01_bad_reviews_by_days_late.png","Source: Olist public dataset (2016–2018). One review per order (latest). Association, not proof of cause.","1–2 star reviews (%)")
single(c3,"Multi-item orders get far more bad reviews, even when on time",
 "Share of 1–2 star reviews on orders delivered on time, by order type",
 "03_bad_reviews_by_order_type.png","Source: Olist public dataset (2016–2018). Sampled comments: 79% of multi-item complaints were missing or partial deliveries.","1–2 star reviews (%)")

# chart 2: grouped horizontal
import numpy as np
stages=['Payment approval','Seller handling','Carrier transit']
on=[c2[0][1],c2[0][2],c2[0][3]]; late=[c2[1][1],c2[1][2],c2[1][3]]
fig,ax=plt.subplots(figsize=(7.5,4.0))
y=np.arange(3); h=0.36
b1=ax.barh(y-h/2-0.01,on,height=h,color=BLUE,label='On time')
b2=ax.barh(y+h/2+0.01,late,height=h,color=ORANGE,label='Late')
for bs,vs in [(b1,on),(b2,late)]:
    for b,v in zip(bs,vs): ax.text(v+0.4,b.get_y()+b.get_height()/2,(f"{v:.1f} days" if v>=0.1 else "under 1 hour"),va='center',fontsize=10.5,color=INK)
ax.set_yticks(y); ax.set_yticklabels(stages); ax.invert_yaxis()
for s in ['top','right','bottom']: ax.spines[s].set_visible(False)
ax.xaxis.grid(True,color=GRID,lw=0.8); ax.set_axisbelow(True); ax.tick_params(length=0)
ax.set_xlim(0,max(late)*1.22); ax.set_xlabel('Median days')
ax.legend(frameon=False,loc='upper right')
fig.text(0.01,1.06,"The extra time in late orders is almost all carrier transit",ha='left',fontsize=14,fontweight='bold')
fig.text(0.01,0.99,"Median days per stage, late vs on-time delivered orders",ha='left',fontsize=10.5,color=INK2)
save(fig,"02_stage_time_late_vs_on_time.png","Source: Olist public dataset (2016–2018). Excludes orders with missing or out-of-order timestamps.")
