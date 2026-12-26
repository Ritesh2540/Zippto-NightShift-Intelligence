"""Zippto management dashboard. Run: streamlit run app.py"""
import streamlit as st
import pandas as pd
import altair as alt
from pathlib import Path
from decision_ui import simulator,behavior
from strategy import portfolio
from dashboard_logic import load, filter_data, metrics, rollup

BASE=Path(__file__).resolve().parent
st.set_page_config(page_title="Zippto | NightShift",page_icon="🌙",layout="wide")
st.markdown("""<style>
.block-container{padding-top:2rem;max-width:1450px}
[data-testid="stMetric"]{border:1px solid #2b3345;background:#171d2b;color:#f2f6ff;border-radius:12px;padding:14px 16px}
[data-testid="stMetricLabel"]{color:#bac5d6}
h1,h2,h3{letter-spacing:-.035em}
</style>""",unsafe_allow_html=True)
@st.cache_data
def get_data(): return load()
m,a=get_data()
def csv(name): return pd.read_csv(BASE/'outputs'/name)
bands=['00-04 Night','04-06 Early','06-22 Core','22-24 Late']
st.markdown('<div style="border-left:4px solid #39d2bd;padding:12px 22px;background:linear-gradient(115deg,#192941,#111626);border-radius:0 14px 14px 0"><span style="letter-spacing:3px;color:#62dfc8;font-size:12px">ZIPPTO &nbsp; / &nbsp; NIGHT OPERATIONS</span><h1 style="color:#f2f6ff;padding:6px 0">NightShift Intelligence</h1></div>',unsafe_allow_html=True)
st.caption("Delivery performance  •  03 Aug – 22 Nov 2026  •  all timestamps IST")
with st.sidebar:
    st.header("Filters")
    scope=st.radio("Period",["Since launch (W9–16)","All 16 weeks","Pre-launch (W1–8)"])
    eligible=list(range(9,17)) if scope.startswith("Since") else list(range(1,17)) if scope.startswith("All") else list(range(1,9))
    cities=st.multiselect("City",sorted(m.city.unique()),default=sorted(m.city.unique()))
    selected_bands=st.multiselect("Hour band (IST)",bands,default=bands)
    week_range=st.slider("Week",min(eligible),max(eligible),(min(eligible),max(eligible)),key=scope)
    groups=st.multiselect("Experiment assignment",["free_delivery","control"],default=["free_delivery","control"])
    st.caption("Repeat rate is recalculated among customers in the selected orders. Experiment comparisons use all assigned users on the Experiment tab.")
    st.divider()
    st.download_button("CFO memo and report", (BASE/'Zippto_Night_Owl_Report.pdf').read_bytes(), 'Zippto_Night_Owl_Report.pdf', 'application/pdf')
    st.download_button("12 answers with SQL", (BASE/'outputs/answer_table.csv').read_bytes(), 'answer_table.csv','text/csv')
weeks=list(range(week_range[0],week_range[1]+1))
f=filter_data(m,cities,selected_bands,weeks,groups);u=filter_data(a,cities,selected_bands,weeks,groups)
k=metrics(f,u)
def money(x):return f"{'-' if x<0 else ''}₹{abs(x):,.2f}" if pd.notna(x) else "—"
def pct(x):return f"{x:.2f}%" if pd.notna(x) else "—"
def large(x):return f"₹{x/1e7:.2f} Cr" if abs(x)>=1e7 else f"₹{x/1e5:.2f} L"
for col,label,val in zip(st.columns(6),['Orders','Net GMV','AOV','CM per order','Repeat rate','On-time'],
 [f"{k['Orders']:,}",large(k['Net GMV']),money(k['AOV']),money(k['CM/order']),pct(k['Repeat rate']),pct(k['On-time %'])]):
    col.metric(label,val)
st.caption(f"Gross GMV {large(k['Gross GMV'])}  •  Contribution {large(k['Contribution'])}  •  Refund rate {pct(k['Refund rate'])}  •  Active customers {k['Active customers']:,}")
with st.expander('Launch decision  ·  All four cities, weeks 9–16', expanded=True):
    st.markdown('**Keep selective coverage and test paid delivery.** Night orders lost ₹21.52 each after store costs. Free delivery raised night orders per assigned user by 14.85%, but reduced night contribution before fixed costs by ₹12.48 per assigned user. The lift fell to nearly zero in the final week.')
overview,pilot,stores,experiment,habit,forecast,qa=st.tabs(["Overview","Profit simulator","Stores","Experiment","Customer habits","Forecast","Ask the data"])
with pilot: simulator(m,cities,BASE)
with habit: behavior(csv)
def tooltip(fields): return [alt.Tooltip(x) for x in fields]
with overview:
    if f.empty: st.info("No orders or store costs in this filter combination.")
    else:
        x,y=st.columns(2)
        w=rollup(f,['week','time_band'])
        with x:
            st.subheader("Demand by week")
            st.altair_chart(alt.Chart(w).mark_line(point=True).encode(x=alt.X('week:O',title='Week'),y=alt.Y('orders:Q',title='Delivered orders'),color=alt.Color('time_band:N',scale=alt.Scale(domain=['Day','Night'],range=['#8ca3c4','#a78bfa'])),tooltip=tooltip(['week','time_band','orders'])),width='stretch')
        with y:
            st.subheader("Contribution per order")
            z=rollup(f,['city','time_band'])
            st.altair_chart(alt.Chart(z).mark_bar().encode(x=alt.X('city:N',title=None),xOffset='time_band:N',y=alt.Y('cm_per_order:Q',title='₹ / order'),color=alt.Color('time_band:N',scale=alt.Scale(domain=['Day','Night'],range=['#8ca3c4','#a78bfa'])),tooltip=tooltip(['city','time_band','orders','cm_per_order'])),width='stretch')
        st.subheader("Margin build")
        waterfall=pd.DataFrame({'step':['Net revenue','Rider','Packaging','Store cost','Contribution'],
             'inr':[f.revenue.sum(),-f.rider.sum(),-f.packaging.sum(),-f.store_cost.sum(),f.contribution.sum()]})
        waterfall['per_order']=waterfall.inr/k['Orders'] if k['Orders'] else 0
        st.altair_chart(alt.Chart(waterfall).mark_bar().encode(x=alt.X('step:N',sort=waterfall.step.tolist(),title=None),y=alt.Y('per_order:Q',title='₹ per order'),color=alt.condition(alt.datum.per_order>=0,alt.value('#58bfaa'),alt.value('#f29b90')),tooltip=tooltip(['step','per_order','inr'])),width='stretch')
        st.caption("Cost-sheet CM uses 22% × (gross GMV − discount) + delivery fee − rider − packaging − fixed night store cost. Net GMV deducts refunds. Refund-adjusted CM is available in the download.")
        st.subheader("Drill-down")
        level=st.selectbox("Break down by",["City → hour band","City → store","Hour (IST)","Week → experiment group"])
        keys={"City → hour band":['city','hour_band'],"City → store":['city','store_id'],"Hour (IST)":['hour'],"Week → experiment group":['week','experiment_group']}[level]
        table=rollup(f,keys)
        repeat=u.groupby(keys).apply(lambda g:100*g.groupby('customer_key').n.sum().ge(2).mean(),include_groups=False).rename('repeat_pct').reset_index() if level!='City → store' and not u.empty else None
        if repeat is not None:table=table.merge(repeat,on=keys,how='left')
        st.dataframe(table.round(2),hide_index=True,width='stretch')
        st.download_button("Download filtered metric details",f.round(4).to_csv(index=False),file_name="zippto_filtered.csv",mime="text/csv")
with experiment:
    st.subheader("Free delivery: frequency lift fades")
    st.caption("Full randomized cohort, study weeks 9–16; not affected by sidebar filters. Intention-to-treat, including users with zero orders.")
    e=csv('experiment_effects.csv')
    w=csv('experiment_weekly.csv')
    chart=alt.Chart(w).encode(x=alt.X('week:O',title='Week after launch (study week)'),tooltip=['week','difference','ci_low','ci_high','p_value'])
    st.altair_chart(alt.layer(chart.mark_area(opacity=.18,color='#a78bfa').encode(y=alt.Y('ci_low:Q',title='Incremental night orders / assigned customer'),y2='ci_high:Q'),
                      chart.mark_line(point=True,color='#a78bfa').encode(y='difference:Q'),
                      alt.Chart(pd.DataFrame({'zero':[0]})).mark_rule(color='#99a4af',strokeDash=[4,4]).encode(y='zero:Q')),width='stretch')
    st.dataframe(e[['metric','free_delivery','control','difference','ci_low','ci_high','p_value','holm_p']].round(6),hide_index=True,width='stretch')
    with st.expander("Randomization and baseline-adjusted sensitivity"):
        st.dataframe(csv('randomization.csv').round(6),width='stretch',hide_index=True)
        st.dataframe(csv('experiment_adjusted.csv').round(6),width='stretch',hide_index=True)
    st.info("Frequency increases, but the marginal variable contribution falls and conversion is not significantly different. Fixed-cost allocation is accounting, not a standalone causal profit estimate.")
with stores:
    st.subheader("Night store break-even")
    st.caption("Full launch period; operating assumptions held constant. Cost = ₹2,300 per store-night. Rank stores through the actual average minus break-even daily volume.")
    s=csv('store_decision.csv').sort_values('cm_per_order',ascending=False)
    s=s[s.city.isin(cities)]
    if cities:
        rank=portfolio(m[m.city.isin(cities)])
        st.caption("Full launch period, selected cities. Protect covers costs. Test volume needs up to 3 more orders per night, redesign shifts up to 12, and review coverage above 12. These are proposed screening thresholds.")
        st.altair_chart(alt.Chart(rank).mark_bar(cornerRadiusEnd=4).encode(y=alt.Y('store_id:N',sort='-x',title=None),x=alt.X('gap:Q',title='Extra orders needed per night (negative = surplus)'),color=alt.Color('action:N',title=None),tooltip=['city','store_id','nightly','target','gap','action']),width='stretch')
        chosen=st.selectbox('Inspect one store',rank.store_id.tolist())
        row=rank[rank.store_id.eq(chosen)].iloc[0]
        st.write(f"**{chosen} · {row.city} · {row.action}**  |  {row.nightly:.2f} orders/night against {row.target:.2f} needed. Contribution ₹{row.cm:,.0f} over 56 nights.")
    st.dataframe(s.round(2),hide_index=True,width='stretch')
    st.info("Prioritize near-break-even Bengaluru/Mumbai sites for staffing or fee tests. Actual shutdown decisions require coverage and demand-transfer tests.")
with qa:
    st.subheader("Ask the data")
    st.caption("Deterministic question-to-metric router. The answer reflects the current sidebar filters; no external LLM or invented results.")
    scope_key=(tuple(cities),tuple(selected_bands),tuple(weeks),tuple(groups))
    if st.session_state.get('chat_scope')!=scope_key:
        st.session_state.chat_scope=scope_key
        st.session_state.messages=[]
    if 'messages' not in st.session_state: st.session_state.messages=[]
    for role,msg in st.session_state.messages:
        with st.chat_message(role):st.write(msg)
    question=st.chat_input("Try: repeat rate, total orders, AOV, margin, or which city loses most?")
    if question:
        q=question.lower()
        if 'city' in q and ('worst' in q or 'los' in q or 'negative' in q):
            r=rollup(f[f.time_band=='Night'],['city']).sort_values('cm_per_order')
            answer=f"{r.iloc[0].city}: {money(r.iloc[0].cm_per_order)} contribution per night order." if not r.empty else "No night orders in this filter."
        else:
            routes=[('repeat','Repeat rate',pct),('on-time','On-time %',pct),('on time','On-time %',pct),('refund','Refund rate',pct),('aov','AOV',money),('average order','AOV',money),('margin','CM/order',money),('contribution','Contribution',large),('gross gmv','Gross GMV',large),('gmv','Net GMV',large),('orders','Orders',lambda x:f"{x:,}")]
            result=next(((label,fmt) for token,label,fmt in routes if token in q),None)
            answer=f"{result[0]}: {result[1](k[result[0]])}." if result else "I can answer orders, gross/net GMV, AOV, margin, repeat rate, on-time %, refund rate, or the worst night city. Please use one of those terms."
        st.session_state.messages.extend([('user',question),('assistant',answer)])
        st.rerun()
with forecast:
    st.subheader("Four-week demand outlook")
    st.caption("Network-wide weekly night demand; naive forecast chosen by four rolling one-step backtests.")
    fc=csv('forecast.csv');actual=csv('weekly.csv').query("time_band=='Night'")
    hist=pd.DataFrame({'week':actual.week,'orders':actual.orders,'type':'Actual'})
    future=pd.DataFrame({'week':fc.week,'orders':fc.forecast_orders,'type':'Forecast'})
    st.altair_chart(alt.Chart(pd.concat([hist,future])).mark_line(point=True).encode(x=alt.X('week:O',title='Study week'),y=alt.Y('orders:Q',title='Night orders'),color='type:N',tooltip=['week','orders','type']),width='stretch')
    st.dataframe(fc,hide_index=True,width='stretch')
    st.caption("Low/high are illustrative ±2× backtest MAE scenarios, not calibrated prediction intervals. Only eight launch weeks available.")
