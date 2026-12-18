"""Load the locked, identified XGBoost members and the dated USGS lookup table."""
from functools import lru_cache
import json
import numpy as np
import pandas as pd
from field_model import (DATA,OUT,ROOT,T,PH,EC,KEY,GEO,RAIN,METER,PROFILES,
                         XGBClassifier,XGBRegressor,digest,fields,infer,matrix,readable)
from season import SEASON, COLUMNS, make
from context_model import HIST
MODES=[p+'_'+s for p in PROFILES+['station'] for s in ['dry','wet']]
LOCK=OUT/'release.json'

@lru_cache(None)
def config():
    return json.loads(LOCK.read_text())


def check():
    for name,h in config()['hashes'].items():
        file=ROOT/name
        if digest(file)!=h:raise ValueError('Changed file: '+name)


@lru_cache(None)
def members(mode):
    spec=config()['models'][mode]
    parts=[]
    for name,weight in spec['weights'].items():
        recipe,kind,rounds=name.split(':')
        path=spec['directory']+'/'+mode+'-'+name.replace(':','-')+'.ubj'
        if digest(ROOT/path)!=config()['hashes'][path]:raise ValueError('Changed model: '+path)
        model=(XGBClassifier if kind=='c' else XGBRegressor)(n_jobs=1)
        model.load_model(ROOT/path)
        assert list(model.feature_names_in_)==spec['inputs']
        parts.append((weight,kind,model))
    return parts


def cutoff(mode):
    return config()['models'][mode]['cutoff']


@lru_cache(None)
def profiles():
    a=pd.read_csv(OUT/'expanded/sites.csv',dtype={'site_id':str},float_precision='round_trip')
    b=pd.read_csv(OUT/'seasonal/seasons.csv',dtype={'site_id':str},float_precision='round_trip')
    for c in SEASON:b[c]=b[c].astype(np.float32)
    assert a.site_id.is_unique and len(b)==12*len(a) and len(a)==607
    assert not b.duplicated(['site_id','month']).any() and set(a.site_id)==set(b.site_id)
    return a,b


def station_x(d):
    a,b=profiles()
    df=d.drop(columns=GEO).copy()
    df['month']=df.date.str[5:7].astype(int)
    df['_original']=df.index
    df=df.merge(a,how='inner',on='site_id',validate='m:1').merge(b,on=['site_id','month'],how='left',validate='m:1')
    if df.empty:return pd.DataFrame(columns=COLUMNS)
    assert df[SEASON+HIST].notna().all(axis=1).all()
    return make(df.set_index('_original'))


def score(mode,x):
    needed=config()['models'][mode]['inputs']
    if not np.isfinite(x[needed].to_numpy(dtype=float)).all():
        raise ValueError('Incomplete model inputs')
    return infer(members(mode),x) if len(x) else np.empty(0)


def predictions(d):
    """Score only complete inputs. The optional U.S. route uses station first, then coordinates."""
    x=matrix(d);sx=station_x(d)
    out=d[KEY+['year','huc8','state_fips','source_group','high']].copy()
    out['known']=out.index.isin(sx.index)
    out['has_rain']=d[RAIN].notna().all(axis=1)&(d[RAIN].diff(axis=1).iloc[:,1:]>=-1e-7).all(axis=1)&d[RAIN[0]].ge(0)
    out['matched']=readable(d)
    out['in_range']=d[T].between(0,45)&d[PH].between(2,12)&d[EC].ge(1)&d[EC].lt(2000)
    for mode in MODES:
        f=sx if mode.startswith('station') else x
        ok=f[config()['models'][mode]['inputs']].notna().all(axis=1)
        if mode.endswith('_wet'):ok&=out.loc[f.index,'has_rain']
        out[mode]=np.nan
        if ok.any():out.loc[f.index[ok],mode]=score(mode,f[ok])
        out[mode+'_cut']=cutoff(mode)
    for suffix in ['dry','wet']:
        f='station_'+suffix
        g='map_'+suffix
        out['route_'+suffix]=out[f].fillna(out[g])
        out['route_'+suffix+'_cut']=np.where(out[f].notna(),cutoff(f),cutoff(g))
    for p in PROFILES+['station','route']:
        f=p+'_wet';g=p+'_dry'
        out[p+'_auto']=out[f].fillna(out[g])
        out[p+'_auto_cut']=out[f+'_cut'].where(out[f].notna(),out[g+'_cut'])
    return out
