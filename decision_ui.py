import json
import altair as alt
import pandas as pd
import streamlit as st
from strategy import portfolio,policies

def rupees(x):
    return f"{'−' if x<0 else ''}₹{abs(x):,.0f}"

def simulator(m,cities,base):
    st.subheader('Can a fee change cover the loss?')
    st.caption('Network • 56 launch nights • 42,000 assigned users • independent of sidebar filters')
    refund=st.toggle('Deduct 22% of refunds from contribution')
    sizes={r['experiment_group']:r['assigned_users'] for r in json.loads((base/'outputs/answers.json').read_text())['12']}
    t=policies(m,sizes,refund)
    paid=t.iloc[1]
    short=-paid['Net contribution']/896
    st.markdown(f"Under paid delivery, each store would still need **{rupees(short)} more per night** on average. That is **{short/2300:.1%}** of fixed night cost.")
    st.dataframe(t.round(0),hide_index=True,width='stretch')
    st.caption('Paid and free scenarios extrapolate each arm’s orders and variable contribution per assigned user to the whole cohort. Fixed costs stay at ₹20,60,800. Capacity, customer mix and spillovers may change under rollout.')
    st.divider()
    st.subheader('Design a store pilot')
    st.caption('Uses sidebar cities and the observed fee mix across both arms for all 56 nights. Other sidebar filters do not apply. All inputs below are assumptions.')
    if not cities:
        st.info('Select a city to model a pilot.')
        return
    m=m[m.city.isin(cities)]
    x,y,z=st.columns(3)
    fee=x.slider('Extra average fee per order (₹)',0,30,0)
    demand=x.slider('Order volume change (%)',-50,80,0)
    rider=y.slider('Rider cost reduction (%)',0,30,0)
    fixed=y.slider('Avoidable store cost (%)',0,50,0)
    discount=z.slider('Discount reduction (%)',0,100,0)
    store=z.selectbox('Store',['All selected stores']+sorted(m.loc[m.time_band.eq('Night'),'store_id'].unique()))
    if store!='All selected stores':m=m[m.store_id.eq(store)]
    d=portfolio(m,fee,demand,rider,fixed,discount,refund)
    unit=(d.unit*d.volume).sum()/d.volume.sum()
    result=d.cm.sum()
    a,b,c=st.columns(3)
    a.metric('Scenario contribution',rupees(result),rupees(result-d.base.sum())+' vs actual')
    b.metric('Per order',f'₹{result/d.volume.sum():,.2f}')
    c.metric('Break-even orders / store-night',f'{d.cost.sum()/unit/56/len(d):.2f}' if unit>0 else 'Unreachable')
    st.write(f"Modelled volume is {d.nightly.mean():.2f} orders per store-night. Each order contributes ₹{unit:.2f} before fixed costs.")
    rows=[]
    for label,args in [('Observed',(0,0,0,0,0)),('Fee and volume',(fee,demand,0,0,0)),('Operations only',(0,0,rider,fixed,0)),('Discount only',(0,0,0,0,discount)),('Combined',(fee,demand,rider,fixed,discount))]:
        q=portfolio(m,*args,refund)
        rows.append([label,q.volume.sum(),q.cm.sum(),q.cm.sum()-q.base.sum(),int(q.cm.ge(0).sum())])
    st.dataframe(pd.DataFrame(rows,columns=['Strategy','Orders','Contribution ₹','Change ₹','Stores ≥ ₹0']).round(1),hide_index=True,width='stretch')
    st.markdown('#### How much demand can the plan lose?')
    curve=pd.DataFrame({'Demand change (%)':range(-50,81,5)})
    curve['Contribution']=d.orders.sum()*unit*(1+curve['Demand change (%)']/100)-d.cost.sum()
    chart=alt.Chart(curve).mark_line(color='#38d5bf',point=True).encode(x='Demand change (%):Q',y=alt.Y('Contribution:Q',title='Contribution (₹)'),tooltip=['Demand change (%)',alt.Tooltip('Contribution:Q',format=',.0f')])
    st.altair_chart(chart+alt.Chart(pd.DataFrame({'zero':[0]})).mark_rule(color='#fb9379').encode(y='zero:Q'),width='stretch')
    st.caption('The curve varies demand only. The model scales orders at constant mix. Fee changes add rupees directly, while ₹1 less discount adds ₹0.22. Demand response is unknown. Check delivery times and rider safety before reducing costs.')
    for name,value in zip(['added_fee','volume_pct','rider_cut_pct','fixed_cut_pct','discount_cut_pct','refund_adjusted'],[fee,demand,rider,fixed,discount,refund]):d[name]=value
    st.download_button('Export pilot assumptions and results',d.to_csv(index=False),'pilot.csv')

def behavior(csv):
    st.subheader('Did the habit last?')
    st.caption('Full randomized cohort • all launch weeks • independent of sidebar filters')
    w=csv('experiment_weekly.csv')
    a,b,c=st.columns(3)
    a.metric('First week lift',f'{w.relative_lift_pct.iloc[0]:+.2f}%')
    b.metric('Final week lift',f'{w.relative_lift_pct.iloc[-1]:+.2f}%')
    c.metric('Night buyers ordering twice or more','85.72%')
    st.write('The waiver effect shrank by 0.0119 orders per assigned user per week from the first four weeks to the last four (95% CI 0.0079–0.0159 decline). Repeat purchases alone cannot show whether people will stay after the waiver ends.')
    st.markdown('#### Daytime orders by prior activity')
    h=csv('day_activity_by_baseline.csv')
    st.altair_chart(alt.Chart(h).mark_bar().encode(x=alt.X('pre_stratum:N',sort=['0','1-2','3-5','6-10','11+'],title='Orders in eight weeks before launch'),xOffset='night_user:N',color=alt.Color('night_user:N',title=None),y=alt.Y('day_orders_per_user:Q',title='Day orders per user since launch'),tooltip=list(h.columns)),width='stretch')
    st.write('Night buyers placed 3.439 daytime orders per user versus 3.437 for others. Customers chose when to order. The randomized waiver changed daytime orders by +0.033 per user (95% CI −0.026 to +0.091). Small gains or displacement remain plausible.')
    st.info('Next test • Randomly withdraw the waiver for some eligible users, retain a comparison group and track four more weeks of repeat orders and total contribution per assigned user.')
