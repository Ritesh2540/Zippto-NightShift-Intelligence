"""Reconciliation tests against the supplied dataset, including dashboard slices."""
import sqlite3, json, math
from pathlib import Path
import pandas as pd
from dashboard_logic import load, filter_data, metrics
B=Path(__file__).resolve().parent
m,a=load()
assert m.orders.sum()==a.n.sum()==316981
assert math.isclose(m.store_cost.sum(),2060800,abs_tol=.01)
cities=sorted(m.city.unique());bands=sorted(m.hour_band.unique());g=['free_delivery','control'];weeks=list(range(9,17))
def test_slice(c,b,w,gr):
    f=filter_data(m,c,b,w,gr);u=filter_data(a,c,b,w,gr);k=metrics(f,u)
    placeholders=lambda x:','.join('?' for _ in x)
    where=' AND '.join(f'{col} IN ({placeholders(vals)})' for col,vals in [('city',c),('hour_band',b),('week',w),('experiment_group',gr)])
    with sqlite3.connect(B/'outputs'/'zippto.sqlite') as con:
        q=pd.read_sql_query('SELECT COUNT(*) n,SUM(net_gmv) net, AVG(gmv) aov, AVG(cm) cm,100.0*AVG(on_time) ontime FROM orders WHERE '+where,con,params=c+b+w+gr).iloc[0]
        repeat=pd.read_sql_query('SELECT 100.0*AVG(n>=2) rate FROM (SELECT customer_id,COUNT(*) n FROM orders WHERE '+where+' GROUP BY customer_id)',con,params=c+b+w+gr).iloc[0].rate
    assert k['Orders']==q.n
    for name,y in [('Net GMV',q.net),('AOV',q.aov),('CM/order',q.cm),('On-time %',q.ontime),('Repeat rate',repeat)]:
        assert math.isclose(k[name],y,rel_tol=1e-8,abs_tol=1e-6),(name,k[name],y)
test_slice(cities,bands,weeks,g)
test_slice(cities,['00-04 Night'],weeks,g)
test_slice(['Hyderabad'],['00-04 Night'],[9,10],['control'])
test_slice(['Mumbai','Bengaluru'],['04-06 Early','22-24 Late'],[11,12,13],g)
with sqlite3.connect(B/'outputs'/'zippto.sqlite') as c:
    assert c.execute("select count(*) from orders").fetchone()[0]==316981
    assert c.execute("select count(*) from store_nights").fetchone()[0]==896
    assert c.execute("select count(*) from assigned_users").fetchone()[0]==42000
    assert c.execute("select count(*) from orders where since_launch=1 and hour<4").fetchone()[0]==29343
    assert c.execute("select count(*)-count(distinct order_id) from raw_order_keys").fetchone()[0]==3702
    assert c.execute("select count(*) from raw_order_keys where created_at like '%Z'").fetchone()[0]==102224
print('PASS – all known totals; 4 dashboard slices reconcile to direct SQL; repeat denominator exact.')
