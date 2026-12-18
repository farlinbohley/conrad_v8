"""V8 field package, immutable original twelve heads plus separate compact station heads."""
import json
from functools import lru_cache
import pandas as pd
import field_release as base
from field_model import ROOT,OUT,DATA,digest,table
from season import month_profile,join,make
from research import compact
MODES=base.MODES+compact.NEW
LOCK=base.LOCK
COLUMNS=base.COLUMNS
profiles=base.profiles
EXTRA=[('pilot','regional_pilot.csv'),('history','regional_history.csv'),('james','james_past.csv')]

@lru_cache(None)
def config():
    return dict(models={**base.config()['models'],**compact.get_config()})

def check():
    base.check();compact.get_config()
    if json.loads((OUT/'review.json').read_text())['standard']!=digest(LOCK):raise ValueError('Base ID')
    for name in compact.NEW:members(name)

def members(mode):
    return compact.members(mode) if mode in compact.NEW else base.members(mode)
def score(mode,x):
    return compact.predict_compact(mode,x) if mode in compact.NEW else base.score(mode,x)
def cutoff(mode):return config()['models'][mode]['cutoff']
def bands():
    return {**json.loads((OUT/'review.json').read_text())['review'],**{k:v['review'] for k,v in compact.get_config().items()}}

def all_sites():
    a,b=profiles()
    core=a.merge(b,on='site_id')
    frames=[core.assign(origin='USGS')]
    for origin,file in EXTRA:
        data=table(DATA/file)
        assert data.date.max()<='2024-12-17'
        frames.append(month_profile(data,2025).assign(origin=origin))
    s=pd.concat(frames,ignore_index=True)
    assert not s.duplicated(['site_id','month']).any()
    return s

def station_x(d):
    a=d.copy()
    a['_idx']=a.index
    x=join(a,all_sites())
    return make(x.set_index('_idx'))
