"""Run from the project root with python smoke_test.py."""
from streamlit.testing.v1 import AppTest
app=AppTest.from_file('app.py',default_timeout=45).run()
assert not app.exception and app.metric[0].value=='173,726'
app.multiselect[1].set_value(['00-04 Night']).run()
assert not app.exception and app.metric[0].value=='29,343' and app.metric[3].value=='-₹21.52'
app.multiselect[0].set_value(['Hyderabad']).run()
assert not app.exception and app.metric[3].value=='-₹52.14'
print('PASS: launch, night and Hyderabad night views')
from strategy import portfolio,policies
from dashboard_logic import load
import numpy as np,pandas as pd
m,_=load()
d=portfolio(m)
assert len(d)==16 and np.allclose(d.cm,d.base)
assert np.isclose(d.cm.sum(),-631513.4296,rtol=1e-10)
assert np.allclose(portfolio(m,fee=10).cm.sum()-d.cm.sum(),293430)
assert np.allclose(portfolio(m,fixed=20).cm.sum()-d.cm.sum(),412160)
e=pd.read_csv('outputs/experiment_effects.csv')
for refund in [False,True]:
    t=policies(m,dict(control=20902,free_delivery=21098),refund)
    name='Night '+('refund-adjusted ' if refund else '')+'variable contribution / assigned user (INR)'
    for i,arm in [(1,'control'),(2,'free_delivery')]:
        assert np.isclose(t.iloc[i]['Net contribution'],42000*e[e.metric==name][arm].iloc[0]-2060800)
next(x for x in app.slider if x.label.startswith('Extra average')).set_value(10).run()
assert not app.exception
app.toggle[0].set_value(True).run()
assert not app.exception
app.multiselect[0].set_value([]).run()
assert not app.exception
print('PASS: pricing, costs, arm projections, refund toggle and empty selection')
