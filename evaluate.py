"""Evaluate locked V8 and V7 on matched observations and summarize deployment constraints."""
from pathlib import Path
import json
import itertools
import numpy as np
import pandas as pd
from field_release import (check,config,score,cutoff,profiles,predictions,station_x,MODES,LOCK)
from field_model import (ROOT,DATA,OUT,T,PH,EC,KEY,GEO,METER,RAIN,LABEL,digest,counts,matrix,table,readable,PROFILES)
from enhance import pool_data

METHODS=['v7']+MODES+[p+'_'+s for p in ['route'] for s in ['dry','wet']]+[p+'_auto' for p in PROFILES+['station','route']]


def stats(d,k):
    margin=d[k].to_numpy()-d[k+'_cut'].to_numpy()
    return counts(d.high,margin,0.)


def bootstrap(d,left,right,reps=5000):
    # Paired resampling of whole watersheds, with replacement. Record-weighted estimands.
    y=d.high.to_numpy(dtype=bool)
    def tally(k):
        z=(d[k]>=d[k+'_cut']).to_numpy()
        return np.column_stack([z&y,z&~y,~z&y,~z&~y])
    cells=pd.DataFrame(np.column_stack([tally(left),tally(right)]))
    by=cells.groupby(d.huc8.to_numpy()).sum().to_numpy()
    n=len(by)
    indices=np.random.default_rng(72619).integers(n,size=(reps,n))
    arr=np.vstack([by.sum(axis=0),by[indices].sum(axis=1)])
    def metrics(z):
        tp,fp,fn,tn=z.T
        with np.errstate(divide='ignore',invalid='ignore'):
            return dict(accuracy=(tp+tn)/(tp+fp+fn+tn),recall=tp/(tp+fn),precision=tp/(tp+fp),
                      specificity=tn/(tn+fp),f1=2*tp/(2*tp+fp+fn),alert_rate=(tp+fp)/(tp+fp+fn+tn))
    a=metrics(arr[:,:4]);b=metrics(arr[:,4:]);rows=[]
    for k in a:
        dif=a[k]-b[k]
        lo,hi=np.nanpercentile(dif[1:],[2.5,97.5])
        rows.append(dict(left=left,right=right,metric=k,basins=n,estimate=dif[0],lo95=lo,hi95=hi,reps=reps))
    return rows


def scopes(name,df,p):
    # all scientific comparisons retain every complete record, even outside the chosen hardware range
    yield 'all',np.ones(len(df),bool)
    yield 'matched',p.matched
    yield 'device_matched',p.matched&p.in_range
    yield 'device_all',p.in_range
    yield 'known',p.matched&p.known
    yield 'new_site',p.matched&~p.known
    if name=='archive':
        for group,x in p.groupby('source_group'):
            yield group,p.matched&p.source_group.eq(group)
        yield 'v7_test_outside_GA',p.matched&p.source_group.eq('v7_test')&p.state_fips.ne('13')
        yield 'outside_GA',p.matched&p.state_fips.ne('13')
    else:
        for tag in ['activity','timestamp']:yield tag,p.matched&df.match.eq(tag)
    for fips in sorted(p.state_fips.unique()):
        yield 'state_'+fips,p.matched&p.state_fips.eq(fips)
    for y in sorted(p.year.unique()):
        yield 'year_'+str(y),p.matched&p.year.eq(y)


def audit(name,d):
    p=predictions(d)
    old=pd.read_csv(DATA/('v7_'+name+'.csv'))
    p=p.merge(old,on=KEY,how='left',validate='1:1')
    assert p.v7.notna().all() and p[KEY].equals(d[KEY])
    p['v7_cut']=.2743
    p.to_csv(OUT/(name+'_predictions.csv'),index=False)
    rows=[]; intervals=[]; ranked=[]
    for scope,where in scopes(name,d,p):
        z=p[where]
        if z.empty: continue
        for k in METHODS:
            sub=z[z[k].notna()]
            if sub.empty:continue
            rows.append(dict(cohort=name,subset=scope,model=k,eligible=len(z),sites=sub.site_id.nunique(),basins=sub.huc8.nunique(),**stats(sub,k)))
        if scope in ['matched','device_matched','v7_test','outside_GA','v7_test_outside_GA']:
            for left,right in [('route_wet','v7'),('map_wet','v7'),('full_wet','v7'),('full_wet','ph_wet'),('full_dry','ph_dry'),('full_wet','full_dry'),('full_dry','temp_dry')]:
                intervals.extend(dict(cohort=name,subset=scope,**r) for r in bootstrap(z,left,right))
            # Same capacity for follow-up, no label-dependent choice of new thresholds.
            budget=int((z.v7>=.2743).sum())
            for k in ['v7','temp_wet','ph_wet','ec_wet','full_dry','full_wet','map_wet','route_wet']:
                rank=np.argsort((z[k+'_cut']-z[k]).to_numpy(),kind='stable')
                hits=int(z.high.to_numpy()[rank[:budget]].sum())
                ranked.append(dict(cohort=name,subset=scope,method=k,n=len(z),budget=budget,tp=hits,fp=budget-hits,positives=int(z.high.sum())))
    report=pd.DataFrame(rows)
    print(name,'matched',int(p.matched.sum()),'device',p.in_range.sum(),'known',int(p.known.sum()))
    print(report[(report.subset=='matched')&report.model.isin(['v7','temp_dry','temp_wet','ph_dry','ph_wet','ec_dry','ec_wet','full_dry','full_wet','map_dry','map_wet','route_dry','route_wet'])][['model','n','tp','fp','fn','tn','accuracy','recall','precision','f1','auc']].round(4).to_string(index=False))
    return rows,intervals,ranked


def run():
    check()
    records=[];intervals=[];capacity=[]
    before=pool_data()
    datasets={name:table(DATA/(name+'.csv')) for name in ['archive','transfer']}
    fresh=datasets['transfer']
    assert len(fresh)==674 and fresh.huc8.nunique()==67 and fresh.site_id.nunique()==108
    for ref in [before,datasets['archive']]:
        for col in ['site_id','huc8','activity']:
            assert set(fresh[col]).isdisjoint(ref[col]),col
    for name,d in datasets.items():
        assert before.date.max()<d.date.min()
        assert set(before.activity).isdisjoint(d.activity)
        a,b,c=audit(name,d)
        records.extend(a);intervals.extend(b);capacity.extend(c)
    pd.DataFrame(records).to_csv(OUT/'metrics.csv',index=False)
    pd.DataFrame(intervals).to_csv(OUT/'paired_intervals.csv',index=False)
    pd.DataFrame(capacity).to_csv(OUT/'equal_capacity.csv',index=False)
    print('Evaluated',digest(LOCK))

if __name__=='__main__':run()
