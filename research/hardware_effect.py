"""Matched sensor ablation, real-device feature eligibility and an illustrative tolerance stress test.
No claim of measured hardware performance. Same date, rainfall, geography policy and source targets.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import json
from itertools import product
import numpy as np
import pandas as pd
from field_model import (ROOT,DATA,OUT,T,PH,EC,KEY,RAIN,GEO,METER,table,counts,readable,matrix)
from field_release import (MODES,check,score,cutoff,profiles)
from context_model import HIST
from season import SEASON,make,month_profile,join
from evaluate import bootstrap

def registry():
    a,b=profiles()
    f=a.merge(b,on='site_id')
    saved=[f]
    for label in ['pilot','history']:
        saved.append(month_profile(table(DATA/('regional_'+label+'.csv')),2025))
    z=pd.concat(saved,ignore_index=True)
    assert not z.duplicated(['site_id','month']).any()
    return z

def in_range(d):
    return d[T].between(0,45)&d[PH].between(2,12)&d[EC].ge(1)&d[EC].lt(2000)


def history(d,sites):
    a=d.copy();a['_idx']=a.index
    return make(join(a,sites).set_index('_idx'))


def compare(d,sites,suffix,review):
    x=matrix(d);sx=history(d,sites);z=d[KEY+['high','huc8']].copy()
    for k in ['temp','ph','ec','full','map','station']:
        mode=k+'_'+suffix
        f=sx if k=='station' else x
        z[k]=pd.Series(score(mode,f),index=f.index)
        z[k+'_cut']=review[mode] if review else cutoff(mode)
    z['route']=z.station.fillna(z['map'])
    z['route_cut']=np.where(z.station.notna(),z.station_cut,z.map_cut)
    return z


def stress(tag,d,sites,suf):
    # Exclude rows near a device guard so all nine scenarios share exactly the same examples.
    guard=d[T].between(.5,44.5)&d[PH].between(2.15,11.85)&d[EC].ge(21)&d[EC].lt(1980)
    a=d[guard].reset_index(drop=True)
    rows=[]
    marks={}
    for case in [(0.,0.,0.)]+list(product([-.5,.5],[-.15,.15],[-20.,20.])):
        q=a.copy()
        q[METER]=a[METER].to_numpy()+np.asarray(case)
        assert in_range(q).all()
        b=compare(q,sites,suf,None)
        for m in ['full','route']:
            flags=(b[m]>=b[m+'_cut']).to_numpy()
            if m not in marks:marks[m]=[]
            marks[m].append(flags)
            rows.append(dict(cohort=tag,weather=suf,model=m,temperature=case[0],ph=case[1],ec=case[2],
                             changes=int((flags!=marks[m][0]).sum()),**counts(a.high,b[m]-b[m+'_cut'],0.)))
    return rows,[dict(cohort=tag,weather=suf,model=k,n=len(a),any_corner_change=int(np.any(np.vstack(v)!=v[0],axis=0).sum())) for k,v in marks.items()]


def run():
    check()
    sites=registry()
    cfg=json.loads((OUT/'review.json').read_text())['review']
    rows=[];perturbed=[];sensitivity=[];coverage=[];pairs=[]
    for tag in ['archive','transfer','regional_test']:
        a=table(DATA/(tag+'.csv'))
        meter=a[METER].notna().all(axis=1)
        d=a[readable(a)&in_range(a)].reset_index(drop=True)
        coverage.append(dict(cohort=tag,all_rows=len(a),all_meters=int(meter.sum()),valid_combo=int(in_range(a).sum()),
                          missing_any=int((~meter).sum()),temp_out=int((a[T].notna()&~a[T].between(0,45)).sum()),
                          ec_high=int(a[EC].ge(2000).sum()),complete_rain=int(readable(a).sum()),matched_device=len(d)))
        for suf in ['dry','wet']:
            for band,review in [('standard',None),('review',cfg)]:
                z=compare(d,sites,suf,review)
                for m in ['temp','ph','ec','full','map','route']:
                    rows.append(dict(cohort=tag,weather=suf,band=band,model=m,profiles=int(z.station.notna().sum()),**counts(z.high,z[m]-z[m+'_cut'],0.)))
                if band=='standard':
                    for x,y in [('full','ph'),('full','ec'),('full','temp'),('route','map')]:
                        pairs.extend(dict(cohort=tag,weather=suf,**row) for row in bootstrap(z,x,y))
            p,s=stress(tag,d,sites,suf)
            perturbed.extend(p);sensitivity.extend(s)
    for name,data in [('sensor_comparison',rows),('meter_stress',perturbed),('meter_switches',sensitivity),('meter_coverage',coverage),('sensor_intervals',pairs)]:
        pd.DataFrame(data).to_csv(OUT/(name+'.csv'),index=False)
    print(pd.DataFrame(coverage).to_string(index=False))
    print(pd.DataFrame(sensitivity).to_string(index=False))

if __name__=='__main__':run()
