"""Answer queries, experiment inference (unit = assigned customer), and bonus checks."""
from pathlib import Path
import json,re,sqlite3
import numpy as np
import pandas as pd
from scipy import stats

BASE=Path(__file__).resolve().parent
OUT=BASE/'outputs'

def read(con,sql):
    return pd.read_sql_query(sql,con)

def welch(a,b):
    """Treatment minus control, Welch CI on independent customer-level means."""
    a,b=np.asarray(a,dtype=float),np.asarray(b,dtype=float)
    ma,mb=a.mean(),b.mean()
    va,vb=a.var(ddof=1)/len(a),b.var(ddof=1)/len(b)
    se=np.sqrt(va+vb)
    df=(va+vb)**2/(va**2/(len(a)-1)+vb**2/(len(b)-1)) if se else np.inf
    diff=ma-mb
    crit=stats.t.ppf(.975,df)
    return {'free_delivery':ma,'control':mb,'difference':diff,'ci_low':diff-crit*se,'ci_high':diff+crit*se,
            'p_value':2*stats.t.sf(abs(diff)/se,df) if se else float(diff==0),
            'relative_lift_pct':100*(ma/mb-1) if mb else np.nan}

def ratio(a,b,den):
    """Ratio of group totals, delta method on per-customer influence values; includes zero-order users."""
    vals=[]
    for x in [a,b]:
        y=x[0];n=x[1];r=y.sum()/n.sum()
        influence=(y-r*n)/n.mean()
        vals.append((r,influence.var(ddof=1)/len(y)))
    (ma,va),(mb,vb)=vals
    diff=ma-mb;se=np.sqrt(va+vb)
    return {'free_delivery':ma,'control':mb,'difference':diff,'ci_low':diff-1.96*se,'ci_high':diff+1.96*se,
            'p_value':2*stats.norm.sf(abs(diff)/se),'relative_lift_pct':100*(ma/mb-1)}

def groups(user,col):
    return [user.loc[user.experiment_group.eq(g),col].to_numpy() for g in ['free_delivery','control']]

def analyze():
    con=sqlite3.connect(OUT/'zippto.sqlite')
    audit=json.loads((OUT/'audit.json').read_text())
    answers={}
    rows=[]
    for q,query in re.findall(r'-- Q(\d+)\n(.*?;)',(BASE/'sql/answers.sql').read_text(),re.S):
        ans=read(con,query)
        answers[q]=ans.to_dict('records')
        rows.append({'question':int(q),'answer':ans.to_json(orient='records',double_precision=8),'query':query})
    pd.DataFrame(rows).to_csv(OUT/'answer_table.csv',index=False)
    (OUT/'answers.json').write_text(json.dumps(answers,indent=2))
    # Cost grid and explicit fixed-cost reconciliation. Cost sheet as stated, separate refund sensitivity.
    e=read(con,"""SELECT city,time_band,hour_band,COUNT(*) orders,SUM(gmv) gross_gmv,
           SUM(refund_gmv) refunds,SUM(net_gmv) net_gmv,AVG(gmv) aov,
           SUM(discount) discounts,SUM(delivery_fee) fees,SUM(net_revenue) net_revenue,
           SUM(rider_cost_per_order) rider_cost,SUM(packaging_cost) packaging,
           SUM(store_cost) store_cost,SUM(cm) contribution,SUM(refund_adjusted_cm) refund_adjusted_contribution,
           AVG(on_time)*100 on_time_pct FROM post GROUP BY city,time_band,hour_band""")
    # If a counterfactual empty store-night exists, charge it to city / night rather than lose it.
    empty=read(con,"SELECT city,SUM(unallocated_cost) empty_cost FROM store_nights GROUP BY city")
    e=e.merge(empty,on='city',how='left')
    e['empty_cost']=np.where(e.time_band.eq('Night'),e.empty_cost,0)
    e['store_cost']+=e.empty_cost
    for col in ['contribution','refund_adjusted_contribution']:
        e[col]-=e.empty_cost
        e[col+'_per_order']=e[col]/e.orders
    e.to_csv(OUT/'unit_economics.csv',index=False)
    assert np.isclose(e.store_cost.sum(),audit['fixed_cost_total'])
    # Store-level cost and break-even scenario, including any zero-order night in fixed cost.
    store=read(con,"""WITH v AS (SELECT city,store_id,COUNT(*) orders,SUM(variable_cm) variable_cm
        FROM post WHERE time_band='Night' GROUP BY city,store_id),
        f AS (SELECT store_id,SUM(fixed_cost) fixed_store_cost,COUNT(*) nights FROM store_nights GROUP BY store_id)
        SELECT v.*,f.fixed_store_cost,f.nights FROM v JOIN f USING(store_id)""")
    store['variable_cm_per_order']=store.variable_cm/store.orders
    store['total_cm']=store.variable_cm-store.fixed_store_cost
    store['cm_per_order']=store.total_cm/store.orders
    store['actual_orders_per_night']=store.orders/store.nights
    store['breakeven_orders_per_night']=(store.fixed_store_cost/store.nights)/store.variable_cm_per_order
    store['required_incremental_orders_per_night']=store.breakeven_orders_per_night-store.actual_orders_per_night
    store.drop(columns=['variable_cm','nights']).sort_values('cm_per_order',ascending=False).to_csv(OUT/'store_decision.csv',index=False)
    weekly=read(con,"""SELECT week,time_band,COUNT(*) orders,SUM(net_gmv) net_gmv,
        AVG(gmv) aov,AVG(on_time)*100 on_time_pct,SUM(cm) contribution
        FROM post GROUP BY week,time_band""")
    weekly.to_csv(OUT/'weekly.csv',index=False)
    # ITT: all 42,000 assigned, retaining non-buyers. No conditioning on post-treatment behaviour.
    u=read(con,'SELECT * FROM assigned_users')
    pre=read(con,"""SELECT customer_id,COUNT(*) pre_orders,SUM(gmv) pre_gmv
        FROM orders WHERE since_launch=0 GROUP BY customer_id""")
    post=read(con,"""SELECT customer_id,time_band,COUNT(*) n,SUM(gmv) gmv,SUM(cm) cm,
        SUM(variable_cm) var_cm,SUM(refund_adjusted_cm) refund_cm,
        SUM(refund_adjusted_variable_cm) refund_var_cm
        FROM post GROUP BY customer_id,time_band""")
    u=u.merge(pre,on='customer_id',how='left')
    for band in ['Night','Day']:
        t=post[post.time_band.eq(band)].drop(columns='time_band').set_index('customer_id').add_prefix(band.lower()+'_')
        u=u.merge(t,left_on='customer_id',right_index=True,how='left')
    numeric=u.select_dtypes('number').columns
    u[numeric]=u[numeric].fillna(0)
    u['night_conversion']=u.night_n.gt(0).astype(int)
    u['day_conversion']=u.day_n.gt(0).astype(int)
    u['total_n']=u.night_n+u.day_n
    u['total_var_cm']=u.night_var_cm+u.day_var_cm
    u['total_cm']=u.night_cm+u.day_cm
    u['total_refund_var_cm']=u.night_refund_var_cm+u.day_refund_var_cm
    u['total_refund_cm']=u.night_refund_cm+u.day_refund_cm
    u['pre_active']=u.pre_orders.gt(0).astype(int)
    u['tenure_days']=(pd.Timestamp('2026-09-28')-pd.to_datetime(u.signup_date)).dt.days
    size=u.experiment_group.value_counts()
    balance=[{'measure':'Sample ratio mismatch (50:50 binomial)','free_delivery':int(size.free_delivery),'control':int(size.control),
             'difference':float(size.free_delivery-size.control),'standardized_diff':None,
             'p_value':stats.binomtest(int(size.free_delivery),len(u),.5).pvalue}]
    city_table=pd.crosstab(u.city,u.experiment_group)
    chi=stats.chi2_contingency(city_table)
    balance.append({'measure':'City distribution (chi-square omnibus)','p_value':chi.pvalue})
    for city in sorted(u.city.unique()):
        u['city_flag']=u.city.eq(city).astype(int)
        a,b=groups(u,'city_flag');r=welch(a,b)
        balance.append({'measure': 'City share: '+city,**r,'standardized_diff':(a.mean()-b.mean())/np.sqrt((a.var(ddof=1)+b.var(ddof=1))/2)})
    for metric in ['pre_orders','pre_gmv','pre_active','tenure_days']:
        a,b=groups(u,metric);r=welch(a,b)
        balance.append({'measure':metric,**r,'standardized_diff':(a.mean()-b.mean())/np.sqrt((a.var(ddof=1)+b.var(ddof=1))/2)})
    pd.DataFrame(balance).to_csv(OUT/'randomization.csv',index=False)
    metrics=[
      ('Night conversion (share of assigned users)','night_conversion'),
      ('Night frequency (orders / assigned user)','night_n'),
      ('Night variable contribution / assigned user (INR)','night_var_cm'),
      ('Night allocated contribution / assigned user (INR)','night_cm'),
      ('Night refund-adjusted variable contribution / assigned user (INR)','night_refund_var_cm'),
      ('Day conversion (share of assigned users)','day_conversion'),
      ('Day frequency (orders / assigned user)','day_n'),
      ('Day variable contribution / assigned user (INR)','day_var_cm'),
      ('Total frequency (orders / assigned user)','total_n'),
      ('Total variable contribution / assigned user (INR)','total_var_cm'),
      ('Total refund-adjusted variable contribution / assigned user (INR)','total_refund_var_cm'),
      ('Total allocated contribution / assigned user (INR)','total_cm')]
    effects=[{'metric':label,**welch(*groups(u,col))} for label,col in metrics]
    for lab,num,den in [('Night AOV (INR)','night_gmv','night_n'),
                        ('Night variable contribution / order (INR)','night_var_cm','night_n'),
                        ('Night allocated contribution / order (INR)','night_cm','night_n'),
                        ('Day AOV (INR)','day_gmv','day_n')]:
        a,b=groups(u,num);ad,bd=groups(u,den)
        effects.append({'metric':lab,**ratio((a,ad),(b,bd),den)})
    # Regression adjustment sensitivity, heteroskedasticity-robust HC1. Only pre-treatment covariates.
    x=pd.concat([pd.Series(1,index=u.index,name='intercept'),
        u.experiment_group.eq('free_delivery').astype(int).rename('treated'),
        u[['pre_orders','pre_gmv','pre_active','tenure_days']],
        pd.get_dummies(u.city,drop_first=True,dtype=int)],axis=1).astype(float).to_numpy()
    inverse=np.linalg.inv(x.T@x)
    adjusted=[]
    for label,col in [metrics[i] for i in (0,1,2,5,6,9,10)]:
        y=u[col].to_numpy();b=inverse@x.T@y;res=y-x@b
        v=inverse@(x.T@(x*res[:,None]**2))@inverse*len(y)/(len(y)-x.shape[1])
        se=np.sqrt(v[1,1]);adjusted.append({'metric':label,'adjusted_difference':b[1],
          'ci_low':b[1]-1.96*se,'ci_high':b[1]+1.96*se,'p_value':2*stats.norm.sf(abs(b[1]/se))})
    pd.DataFrame(adjusted).to_csv(OUT/'experiment_adjusted.csv',index=False)
    effects=pd.DataFrame(effects)
    # Holm across all listed exploratory effects; primary frequency pre-specified by Q12.
    p=effects.p_value.to_numpy();order=np.argsort(p);adj=np.empty(len(p))
    adj[order]=np.minimum(1,np.maximum.accumulate(p[order]*(len(p)-np.arange(len(p)))))
    effects['holm_p']=adj
    effects.to_csv(OUT/'experiment_effects.csv',index=False)
    w=read(con,"SELECT customer_id,week,COUNT(*) n FROM post WHERE time_band='Night' GROUP BY customer_id,week")
    w=w.pivot(index='customer_id',columns='week',values='n').reindex(columns=range(9,17)).fillna(0).add_prefix('week_')
    u=u.merge(w,left_on='customer_id',right_index=True,how='left');cols=[f'week_{i}' for i in range(9,17)];u[cols]=u[cols].fillna(0)
    wk=pd.DataFrame([{'week':i,**welch(*groups(u,f'week_{i}'))} for i in range(9,17)])
    wk.to_csv(OUT/'experiment_weekly.csv',index=False)
    u['late_minus_early']=u[cols[4:]].mean(axis=1)-u[cols[:4]].mean(axis=1)
    novelty=welch(*groups(u,'late_minus_early'))
    (OUT/'novelty.json').write_text(json.dumps(novelty,indent=2))
    # Bonus: observational day activity; restrict to baseline-active customers for a sensitivity.
    u['night_user']=np.where(u.night_n.gt(0),'Night adopter','Non-adopter')
    comparison=u.groupby('night_user').agg(users=('customer_id','size'),day_orders_per_user=('day_n','mean'),
             pre_orders_per_user=('pre_orders','mean')).reset_index()
    comparison.to_csv(OUT/'day_activity.csv',index=False)
    # Additional descriptive baseline-to-post comparison, pre-count strata control for baseline engagement.
    u['pre_stratum']=pd.cut(u.pre_orders,[-1,0,2,5,10,np.inf],labels=['0','1-2','3-5','6-10','11+'])
    u.groupby(['pre_stratum','night_user'],observed=True).agg(users=('customer_id','size'),day_orders_per_user=('day_n','mean')).reset_index().to_csv(OUT/'day_activity_by_baseline.csv',index=False)
    # Forecast: compare last-value vs expanding mean vs OLS linear trend, rolling origins 4..7; select lowest MAE.
    n=weekly.loc[weekly.time_band.eq('Night')].sort_values('week').orders.to_numpy(dtype=float)
    def forecast(x,h,method):
        if method=='last_value': return np.repeat(x[-1],h)
        if method=='mean': return np.repeat(x.mean(),h)
        return np.maximum(0,np.polyval(np.polyfit(np.arange(len(x)),x,1),np.arange(len(x),len(x)+h)))
    models=['last_value','mean','trend'];err={m:float(np.mean([abs(forecast(n[:i],1,m)[0]-n[i]) for i in range(4,len(n))])) for m in models}
    best=min(err,key=err.get);pred=forecast(n,4,best)
    # Indicative one-step backtest MAE; no claimed 95% coverage with just four errors.
    pd.DataFrame({'week':range(17,21),'forecast_orders':pred.round().astype(int),'low_scenario':np.maximum(0,pred-2*err[best]).round().astype(int),'high_scenario':(pred+2*err[best]).round().astype(int)}).to_csv(OUT/'forecast.csv',index=False)
    (OUT/'forecast_method.json').write_text(json.dumps({'selected':best,'rolling_one_step_mae':err,'historical_weekly_orders':n.tolist(),'scenario':'forecast +/- 2*rolling MAE, not a calibrated interval'},indent=2))
    # Dashboard inputs are minimal, pseudonymous derived facts, excluding raw identifiers and detailed timestamps.
    con.close()
    print(effects.to_string(index=False));print('\nBALANCE\n',pd.DataFrame(balance).to_string(index=False))
    print('\nNOVELTY',novelty,'\nWEEKLY\n',wk.to_string(index=False));print('\nBONUS\n',comparison.to_string(index=False));print(err,pred)

if __name__=='__main__':
    analyze()
