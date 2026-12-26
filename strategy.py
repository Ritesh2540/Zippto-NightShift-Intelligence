"""Night economics. Apply fixed costs once, outside the randomized arms."""
import numpy as np
import pandas as pd

def portfolio(m,fee=0,demand=0,rider=0,fixed=0,discount=0,refund=False):
    d=m.query("week >= 9 and time_band == 'Night'").groupby(['city','store_id'],as_index=False).sum(numeric_only=True)
    d['base']=d.refund_adjusted_contribution if refund else d.contribution
    d['unit']=(d.base+d.store_cost+d.rider*rider/100+.22*d.discount*discount/100)/d.orders+fee
    d['cost']=d.store_cost*(1-fixed/100)
    d['volume']=d.orders*(1+demand/100)
    d['cm']=d.unit*d.volume-d.cost
    d['nightly']=d.volume/56
    d['target']=d.cost/56/d.unit.where(d.unit>0)
    d['gap']=d.target-d.nightly
    d['action']=np.select([d.cm>=0,d.gap<=3,d.gap<=12],['Protect','Test volume','Redesign shifts'],'Review coverage')
    return d.sort_values('cm')

def policies(m,assigned,refund=False):
    d=m.query("week >= 9 and time_band == 'Night'")
    F=d.store_cost.sum()
    v=d.refund_adjusted_contribution if refund else d.contribution
    out=[['Observed mix',d.orders.sum(),v.sum()+F,F,v.sum()]]
    for group,label in [('control','Paid for all'),('free_delivery','Free for all')]:
        take=d.experiment_group.eq(group)
        factor=sum(assigned.values())/assigned[group]
        vc=(v+d.store_cost)[take].sum()*factor
        out.append([label,d.orders[take].sum()*factor,vc,F,vc-F])
    return pd.DataFrame(out,columns=['Policy','Orders','Variable CM','Store cost','Net contribution'])
