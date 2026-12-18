"""Local threshold experiment, separate from the firmware. Never reads the 2025+ studies."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from field_model import T,PH,EC,KEY,RAIN,DATA,ROOT,OUT,table,counts,matrix,digest
from field_extension import check,score,cutoff,bands
from season import month_profile,join,make
from hardware_effect import in_range
from field_check import quantize
from virginia_source import PLAN,FROZEN,verify
import numpy as np
import pandas as pd

PROBES=['temp','ph','ec','full']
EXPERIMENTS=PROBES+['mean_ph_combo']

def frames(history,test,y):
    data=quantize(test[in_range(test)])
    d=data[in_range(data)].reset_index(drop=True)
    d['_idx']=d.index
    assert d.year.min()>=y
    for c in RAIN:d[c]=np.nan
    ref=month_profile(history,y)
    s=join(d,ref).set_index('_idx')
    z=d[KEY+['high','huc8','year']].copy()
    z['known']=z.index.isin(s.index)
    historical=make(s) if not s.empty else None
    base=matrix(d)
    for key in PROBES:
        local='station_dry' if key=='full' else 's_'+key+'_dry'
        fallback='map_dry' if key=='full' else key+'_dry'
        z[key]=score(fallback,base)
        if historical is not None:z.loc[s.index,key]=score(local,historical)
        for tag,f in [('standard',cutoff),('review',lambda k:bands()[k])]:
            z[key+'_'+tag]=np.where(z.known,f(local),f(fallback))
    z['mean_ph_combo']=(z.full+z.ph)/2.
    return z
def primary(d):
    assert d.year.max()<=2024 and d.date.max()<='2024-12-17'
    applications=[]
    for yr,g in d[d.year>=2014].groupby('year'):
        past=d[d.date<=str(yr-1)+'-12-17'].copy()
        assert past.date.max()<g.date.min()
        applications.append(frames(past,g,yr))
    q=pd.concat(applications,ignore_index=True)
    res={}
    for flag,g in q.groupby('known'):
        p=g[g.high.eq(1)]
        assert len(p)>=30 and g.site_id.nunique()>=10
        group='station' if flag else 'no_profile'
        res[group]=dict(n=len(g),events=len(p),sites=g.site_id.nunique(),cutoff={})
        for m in EXPERIMENTS:
            values=np.sort(p[m].to_numpy())
            index=len(values)-int(np.ceil(.85*len(values)))
            cut=float(np.floor(values[index]*1000)/1000)
            info=counts(g.high,g[m],cut)
            assert info['recall']>=.85
            res[group]['cutoff'][m]=cut
    return q,res

def freeze():
    check();verify()
    files=[PLAN,Path(__file__),DATA/'james_past.csv',DATA/'virginia_past.csv',ROOT/'field_extension.py']
    obj=dict(description='New station study. V8 weights fixed. Apply known and no-profile models to earlier 2014-24 visits, recomputing eligible station history each January. Prior to the new test, choose the highest cutoff rounded down to thousandths catching 85% of older elevated results in each of the two groups. Primary transfer is James cutoffs on other Virginia watersheds. Local cutoffs and the equal-weight average are secondary. Include missing station fallback in all results.',
        inputs={str(p.relative_to(ROOT)):digest(p) for p in files},thresholds={})
    for region in ['james','virginia']:
        q,spec=primary(table(DATA/(region+'_past.csv')))
        q.to_csv(OUT/(region+'_calibration.csv'),index=False)
        obj['thresholds'][region]=spec
        print(region,spec)
    text=json.dumps(obj,indent=2)+'\n'
    if FROZEN.exists() and FROZEN.read_text()!=text:raise RuntimeError('Preserve the locked alternative')
    FROZEN.write_text(text)
    print('Frozen',digest(FROZEN))
if __name__=='__main__':freeze()
