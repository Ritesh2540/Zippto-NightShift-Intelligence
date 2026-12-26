"""Reproducible Zippto v1.1 cleaning, accounting and SQLite answer build."""
from pathlib import Path
import argparse, json, sqlite3
import pandas as pd
import numpy as np

BASE = Path(__file__).resolve().parent
LAUNCH = pd.Timestamp("2026-09-28")
END = pd.Timestamp("2026-11-23")  # exclusive; 56 complete launch nights
CITY = {'bengaluru':'Bengaluru','bangalore':'Bengaluru','blr':'Bengaluru',
        'mumbai':'Mumbai','bombay':'Mumbai','gurugram':'Gurugram','gurgaon':'Gurugram',
        'hyderabad':'Hyderabad','hyd':'Hyderabad'}

def build(raw: Path, out: Path):
    out.mkdir(parents=True, exist_ok=True)
    r = pd.read_csv(raw/'orders.csv')
    customers = pd.read_csv(raw/'customers.csv')
    stores = pd.read_csv(raw/'stores.csv')
    riders = pd.read_csv(raw/'riders.csv')
    assignment = pd.read_csv(raw/'experiment_assignment.csv')
    costs = json.loads((raw/'cost_sheet.json').read_text())
    rider_cost = pd.read_csv(raw/'cost_rider_by_hour.csv')
    r['raw_city'] = r.city
    r['city'] = r.city.str.strip().str.lower().map(CITY)
    utc = r.created_at.str.endswith('Z')
    assert utc.eq(r.source_system.eq('legacy_pos')).all()
    wall = pd.to_datetime(r.created_at, format='mixed', utc=True).dt.tz_localize(None)
    r['timestamp_ist'] = wall + pd.to_timedelta(utc.astype(int)*330, unit='m')
    r['is_utc'] = utc.astype(int)
    assert r.city.notna().all() and r.timestamp_ist.notna().all()
    rawcol = [c for c in r if c not in ['raw_city','timestamp_ist','is_utc','city']]
    rawcol += ['raw_city']  # exact row equality uses original city
    exact = int(r.duplicated(rawcol).sum())
    duplicate_ids = int(r.duplicated('order_id').sum())
    # Distinct representations of the selfsame record are safe ONLY after validation.
    canonical_cols = [c for c in r if c not in ['raw_city','created_at','source_system','is_utc']]
    assert len(r.drop_duplicates(canonical_cols)) == r.order_id.nunique(), 'conflicting duplicate order IDs'
    d = r.drop_duplicates('order_id').copy()
    non_test = d[~d.is_test].copy()
    refunds = non_test[non_test.status.eq('REFUNDED')].copy()
    refunds['parent_id'] = refunds.order_id.str.replace(r'-R$','',regex=True)
    delivered = non_test[non_test.status.eq('DELIVERED')].copy()
    assert refunds.order_id.str.endswith('-R').all() and refunds.gmv.lt(0).all()
    assert refunds.parent_id.isin(delivered.order_id).all()
    assert refunds.parent_id.is_unique
    assert delivered.gmv.gt(0).all() and delivered.delivered_minutes.notna().all()
    assert delivered.timestamp_ist.between('2026-08-03',END,inclusive='left').all()
    refund_agg = refunds.groupby('parent_id').agg(refund_gmv=('gmv',lambda s:-s.sum()),
                                                refund_discount=('discount',lambda s:-s.sum()))
    f = delivered.merge(refund_agg,left_on='order_id',right_index=True,how='left',validate='one_to_one')
    f[['refund_gmv','refund_discount']] = f[['refund_gmv','refund_discount']].fillna(0)
    assert f.refund_gmv.le(f.gmv).all()
    assert f.refund_discount.le(f.discount).all()
    for df,key in [(customers,'customer_id'),(stores,'store_id'),(riders,'rider_id'),(assignment,'customer_id')]:
        assert df[key].is_unique
    assert set(customers.customer_id)==set(assignment.customer_id)
    for col, lookup in [('customer_id',customers),('store_id',stores),('rider_id',riders)]:
        dim=f[[col,'city']].merge(lookup[[col,'city']],on=col,how='left',suffixes=('','_dim'),validate='many_to_one')
        assert dim.city.eq(dim.city_dim).all(), f'{col} mismatch'
    f=f.merge(stores[['store_id','night_enabled']],on='store_id',validate='many_to_one')
    f=f.merge(assignment,on='customer_id',validate='many_to_one')
    f['date_ist']=f.timestamp_ist.dt.strftime('%Y-%m-%d')
    f['hour']=f.timestamp_ist.dt.hour
    f['time_band']=np.where(f.hour<4,'Night','Day')
    f['hour_band']=pd.cut(f.hour,[-1,3,5,21,23],labels=['00-04 Night','04-06 Early','06-22 Core','22-24 Late']).astype(str)
    f['week']=((f.timestamp_ist.dt.normalize()-pd.Timestamp('2026-08-03')).dt.days//7+1).astype(int)
    f['since_launch']=(f.timestamp_ist>=LAUNCH).astype(int)
    f['on_time']=(f.delivered_minutes<=f.promised_minutes).astype(int)
    f['net_gmv']=f.gmv-f.refund_gmv
    f=f.merge(rider_cost,on='hour',validate='many_to_one')
    f['packaging_cost']=costs['packaging_cost_per_order']
    # Q6 primary follows the explicit cost-sheet formula, with refunds as sensitivity.
    f['net_revenue']=costs['gross_margin_on_goods']*(f.gmv-f.discount)+f.delivery_fee
    f['refund_adjusted_revenue']=costs['gross_margin_on_goods']*(f.net_gmv-f.discount+f.refund_discount)+f.delivery_fee
    f['variable_cm']=f.net_revenue-f.rider_cost_per_order-f.packaging_cost
    f['refund_adjusted_variable_cm']=f.refund_adjusted_revenue-f.rider_cost_per_order-f.packaging_cost
    night=f[(f.since_launch==1)&f.time_band.eq('Night')]
    assert night.night_enabled.all()
    nights=stores[stores.night_enabled][['store_id','city']].merge(
        pd.DataFrame({'date_ist':pd.date_range(LAUNCH,END-pd.Timedelta(days=1)).strftime('%Y-%m-%d')}),how='cross')
    nights['week']=((pd.to_datetime(nights.date_ist)-pd.Timestamp('2026-08-03')).dt.days//7+1).astype(int)
    counts=night.groupby(['store_id','date_ist']).size().rename('night_orders').reset_index()
    nights=nights.merge(counts,on=['store_id','date_ist'],how='left',validate='one_to_one')
    nights.night_orders=nights.night_orders.fillna(0).astype(int)
    nights['fixed_cost']=costs['night_store_cost_per_store_per_night_inr']
    nights['allocated_per_order']=nights.fixed_cost/nights.night_orders.replace(0,np.nan)
    nights['unallocated_cost']=np.where(nights.night_orders.eq(0),nights.fixed_cost,0)
    f=f.merge(nights[['store_id','date_ist','allocated_per_order']],on=['store_id','date_ist'],how='left',validate='many_to_one')
    f['store_cost']=np.where(f.time_band.eq('Night') & f.since_launch.eq(1),f.allocated_per_order,0)
    assert f.store_cost.notna().all()
    f['cm']=f.variable_cm-f.store_cost
    f['refund_adjusted_cm']=f.refund_adjusted_variable_cm-f.store_cost
    assert np.isclose(f.store_cost.sum()+nights.unallocated_cost.sum(), nights.fixed_cost.sum())
    audit={
      'raw_rows':len(r),'raw_utc':int(utc.sum()),'raw_ist':int((~utc).sum()),
      'raw_city_alias_rows':int(r.raw_city.ne(r.city).sum()),'city_labels_before':int(r.raw_city.nunique()),'city_labels_after':int(r.city.nunique()),
      'raw_night_class_changed':int(((wall.dt.hour<4)!=(r.timestamp_ist.dt.hour<4)).sum()),
      'raw_launch_class_changed':int(((wall>=LAUNCH)!=(r.timestamp_ist>=LAUNCH)).sum()),
      'exact_duplicate_rows':exact,'normalized_duplicate_rows':duplicate_ids-exact,'all_duplicate_rows':duplicate_ids,
      'duplicate_status':r[r.duplicated('order_id')].status.value_counts().to_dict(),
      'after_dedup':len(d),'raw_test_rows':int(r.is_test.sum()),'unique_test_rows':int(d.is_test.sum()),'after_test_removal':len(non_test),
      'cancelled_excluded':int(non_test.status.eq('CANCELLED').sum()),'refund_rows_joined':len(refunds),'delivered_clean':len(f),
      'refund_discount_nonzero':int(refunds.discount.ne(0).sum()),'unmatched_refunds':0,'conflicting_duplicates':0,'remaining_duplicate_ids':int(f.order_id.duplicated().sum()),
      'missing_delivered_minutes':int(f.delivered_minutes.isna().sum()),'raw_missing_promo_codes':int(r.promo_code.isna().sum()),
      'post_launch_orders':int(f.since_launch.sum()),'post_launch_night_orders':len(night),
      'store_nights':len(nights),'empty_store_nights':int(nights.night_orders.eq(0).sum()),
      'fixed_cost_total':float(nights.fixed_cost.sum()),'unallocated_cost_total':float(nights.unallocated_cost.sum()),
      'study_start':'2026-08-03','launch':'2026-09-28','end_inclusive':'2026-11-22'}
    (out/'audit.json').write_text(json.dumps(audit,indent=2))
    r.groupby(['raw_city','city']).size().rename('raw_rows').reset_index().to_csv(out/'city_mapping.csv',index=False)
    f=f.drop(columns=['raw_city','created_at','source_system','is_utc','allocated_per_order'])
    cohort=customers.merge(assignment,on='customer_id',validate='one_to_one')
    db=out/'zippto.sqlite'
    if db.exists():db.unlink()
    with sqlite3.connect(db) as con:
        r[['order_id','created_at','source_system']].to_sql('raw_order_keys',con,index=False)
        f.to_sql('orders',con,index=False)
        nights.to_sql('store_nights',con,index=False)
        cohort.to_sql('assigned_users',con,index=False)
        # Audit is derived from raw rows; allow Q10/Q11 to run in SQL without redistributing raw data.
        pd.DataFrame([{'metric':k,'value':v} for k,v in audit.items() if isinstance(v,(int,float))]).to_sql('audit',con,index=False)
        con.execute('CREATE UNIQUE INDEX idx_order ON orders(order_id)')
        con.execute('CREATE INDEX idx_launch ON orders(since_launch,time_band,city)')
        con.execute('CREATE INDEX idx_user ON orders(customer_id)')
        con.execute('CREATE VIEW post AS SELECT * FROM orders WHERE since_launch=1')
    return f,nights,cohort,audit

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--raw',type=Path,default=BASE/'data'/'raw');p.add_argument('--out',type=Path,default=BASE/'outputs')
    a=p.parse_args();f,n,c,au=build(a.raw,a.out);print(json.dumps(au,indent=2))
