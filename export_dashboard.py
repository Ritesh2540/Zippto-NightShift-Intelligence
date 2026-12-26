"""Create privacy-minimized aggregates: no raw order IDs, rider IDs or original customer IDs."""
import sqlite3
from pathlib import Path
import pandas as pd
import numpy as np
BASE=Path(__file__).resolve().parent
with sqlite3.connect(BASE/'outputs'/'zippto.sqlite') as c:
    metrics=pd.read_sql_query("""SELECT city,store_id,week,hour,hour_band,time_band,experiment_group,
         COUNT(*) orders,SUM(gmv) gross_gmv,SUM(net_gmv) net_gmv,SUM(refund_gmv) refund_gmv,
         SUM(discount) discount,SUM(delivery_fee) delivery_fee,SUM(net_revenue) revenue,
         SUM(rider_cost_per_order) rider,SUM(packaging_cost) packaging,SUM(store_cost) store_cost,
         SUM(cm) contribution,SUM(refund_adjusted_cm) refund_adjusted_contribution,SUM(on_time) on_time_orders
         FROM orders GROUP BY city,store_id,week,hour,hour_band,time_band,experiment_group""",c)
    activity=pd.read_sql_query("""SELECT customer_id,city,week,hour,hour_band,time_band,experiment_group,COUNT(*) n
        FROM orders GROUP BY customer_id,city,week,hour,hour_band,time_band,experiment_group""",c)
    # Deterministic opaque permutation: keys support repeat counting, but source IDs are not included.
    ids=sorted(activity.customer_id.unique()); keys=np.random.default_rng(20261221).permutation(len(ids))
    activity['customer_key']=activity.customer_id.map(dict(zip(ids,keys)))
    activity=activity.drop(columns='customer_id')
    # Empty store nights are a separate overhead pool to avoid silent cost loss.
    overhead=pd.read_sql_query("SELECT city,store_id,week,SUM(unallocated_cost) empty_cost FROM store_nights GROUP BY city,store_id,week HAVING SUM(unallocated_cost)>0",c)
    if len(overhead):
        # If any, allocate to time buckets by 1/4 across hours and group by assigned-user mix.
        mix=pd.read_sql_query("SELECT experiment_group,COUNT(*) n FROM assigned_users GROUP BY experiment_group",c)
        mix['weight']=mix.n/mix.n.sum()
        extra=overhead.merge(pd.DataFrame({'hour':range(4)}),how='cross').merge(mix[['experiment_group','weight']],how='cross')
        extra['hour_band']='00-04 Night';extra['time_band']='Night'
        extra['store_cost']=extra.empty_cost*extra.weight/4
        extra['contribution']=-extra.store_cost
        extra['refund_adjusted_contribution']=-extra.store_cost
        metrics=pd.concat([metrics,extra.reindex(columns=metrics.columns).fillna(0)],ignore_index=True)
    (BASE/'data').mkdir(exist_ok=True)
    metrics.to_csv(BASE/'data'/'dashboard_metrics.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    activity.to_csv(BASE/'data'/'dashboard_activity.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    assert metrics.orders.sum()==activity.n.sum()
    assert np.isclose(metrics.store_cost.sum(),2060800)
    print('Exported',len(metrics),len(activity),'rows; orders reconciled')
