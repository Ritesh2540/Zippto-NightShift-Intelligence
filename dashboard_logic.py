"""Shared pure KPI logic for Streamlit and tests."""
from pathlib import Path
import pandas as pd
import numpy as np
BASE=Path(__file__).resolve().parent

def load():
    return (pd.read_csv(BASE/'data'/'dashboard_metrics.csv.gz'),
            pd.read_csv(BASE/'data'/'dashboard_activity.csv.gz'))
def filter_data(df,cities,bands,weeks,groups):
    return df[df.city.isin(cities)&df.hour_band.isin(bands)&df.week.isin(weeks)&df.experiment_group.isin(groups)]
def metrics(m,a):
    orders=m.orders.sum()
    gross=m.gross_gmv.sum()
    customers=a.groupby('customer_key').n.sum()
    return {'Orders':int(orders),'Gross GMV':gross,'Net GMV':m.net_gmv.sum(),
            'AOV':gross/orders if orders else np.nan,'CM/order':m.contribution.sum()/orders if orders else np.nan,
            'Contribution':m.contribution.sum(),'Repeat rate':100*customers.ge(2).mean() if len(customers) else np.nan,
            'On-time %':100*m.on_time_orders.sum()/orders if orders else np.nan,
            'Refund rate':100*m.refund_gmv.sum()/gross if gross else np.nan,
            'Active customers':len(customers)}
def rollup(m,keys):
    x=m.groupby(keys,as_index=False).agg(orders=('orders','sum'),gross_gmv=('gross_gmv','sum'),net_gmv=('net_gmv','sum'),
        contribution=('contribution','sum'),revenue=('revenue','sum'),rider=('rider','sum'),packaging=('packaging','sum'),
        store_cost=('store_cost','sum'),on_time_orders=('on_time_orders','sum'))
    x['aov']=x.gross_gmv/x.orders.replace(0,np.nan)
    x['cm_per_order']=x.contribution/x.orders.replace(0,np.nan)
    x['on_time_pct']=100*x.on_time_orders/x.orders.replace(0,np.nan)
    return x
