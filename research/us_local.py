"""Test station adaptation without refitting V8.0, including coverage limits."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import json
import numpy as np
import pandas as pd
from field_model import DATA,OUT,KEY,T,PH,EC,RAIN,table,digest,counts,matrix,readable
from field_release import LOCK,check,cutoff,score
from season import month_profile,join,make,SEASON
from evaluate import bootstrap,stats


def run(n):
    check()
    pilot=n=='pilot'
    prior=table(DATA/('regional_pilot.csv' if pilot else 'regional_history.csv'))
    ds=table(DATA/('transfer.csv' if pilot else 'regional_test.csv'))
    assert prior.date.max()<='2024-12-17' and ds.date.min()>='2025-01-01'
    assert set(prior.activity).isdisjoint(ds.activity)
    for nm in ['train','additional','archive']+([] if pilot else ['transfer']):
        other=table(DATA/(nm+'.csv'))
        for k in ['huc8','site_id']:
            assert set(ds[k]).isdisjoint(other[k])
    prof=month_profile(prior,2025)
    valid=ds[readable(ds)].copy()
    valid['_row']=valid.index
    matched=join(valid,prof).set_index('_row')
    context=make(matched)
    x=matrix(valid)
    out=valid[KEY+['state_fips','huc8','high','match']].copy()
    out['known']=out.index.isin(matched.index)
    out['in_range']=valid[T].between(0,45)&valid[EC].ge(1)&valid[EC].lt(2000)&valid[PH].between(2,12)
    out['prior_rate']=matched.rate
    out['prior_rate_cut']=.5
    for suf in ['dry','wet']:
        for mode in ['full_'+suf,'map_'+suf]:
            out[mode]=score(mode,x);out[mode+'_cut']=cutoff(mode)
        mode='station_'+suf
        out.loc[matched.index,mode]=score(mode,context)
        out[mode+'_cut']=cutoff(mode)
        out['route_'+suf]=out[mode].fillna(out['map_'+suf])
        out['route_'+suf+'_cut']=np.where(out.known,cutoff(mode),cutoff('map_'+suf))
    out.to_csv(OUT/(n+'_updated_predictions.csv'),index=False)
    rows=[];intervals=[]
    groups=[('matched',out),('profiled',out[out.known]),('no_profile',out[~out.known]),('device',out[out.in_range])]
    groups.extend(('state_'+s,g) for s,g in out.groupby('state_fips'))
    for scope,g in groups:
        if g.empty:continue
        for k in ['map_wet','full_wet','map_dry','full_dry','station_wet','station_dry','route_wet','route_dry','prior_rate']:
            if g[k].isna().any():continue
            rows.append(dict(subset=scope,method=k,sites=g.site_id.nunique(),basins=g.huc8.nunique(),known=int(g.known.sum()),**stats(g,k)))
        if scope in ['matched','profiled','device']:
            for k in ['wet','dry']:
                intervals.extend(dict(subset=scope,**x) for x in bootstrap(g,'route_'+k,'map_'+k))
    report=pd.DataFrame(rows)
    report.to_csv(OUT/(n+'_updated_metrics.csv'),index=False)
    pd.DataFrame(intervals).to_csv(OUT/(n+'_updated_intervals.csv'),index=False)
    print(n,'coverage',len(valid),len(matched),matched.site_id.nunique(),len(ds))
    print(report[report.subset.isin(['matched','profiled'])][['subset','method','n','tp','fp','fn','tn','accuracy','recall','precision','auc']].round(3).to_string(index=False))

if __name__=='__main__':run(sys.argv[1])
