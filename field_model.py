"""Conrad Field V8. Training and portable feature definition (no hardware imports)."""
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd
from scipy.special import ndtr
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold
from xgboost import XGBRegressor, XGBClassifier

ROOT=Path(__file__).resolve().parent
DATA, OUT = ROOT/'data', ROOT/'results'
KEY=['site_id','date']
T,PH,EC='water_temp_c','ph','specific_conductance_us_cm'
RAIN=[f'rain_{n}d_mm' for n in (1,2,3,7)]
METER=[T,PH,EC]
GEO=['latitude','longitude']
LABEL='ecoli_per_100ml'
TARGET=235.
LOG_THRESHOLD=np.log10(1+TARGET)
PROFILES=['temp','ph','ec','full','map']
# The same physical feature slots are used in Python, the browser and the microcontroller.
COLUMNS=['temp','ph','log_ec','sin','cos','hour','r1','r2','r3','r7','day2','day3','day4_7','weighted','lat','lon','log_fnu']
# name -> depth, learning rate, max trees, time half-life, site balance, minimum child weight
RECIPES={'small':(3,.055,240,0,0,15), 'medium':(5,.055,300,9,0,10),
         'balanced':(4,.055,260,12,.50,13), 'detail':(6,.045,360,0,.25,10)}
KINDS=['c','r']
# Weighted mixtures are chosen from this set before touching any 2025+ test labels.
CHECKS=(80,150,240)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def table(path):
    d=pd.read_csv(path,dtype={'huc8':str,'state_fips':str,'site_id':str,'activity':str})
    assert not d.duplicated(KEY).any() and d.huc8.str.fullmatch('[0-9]{8}').all()
    assert d[LABEL].notna().all() and (d[LABEL]>=0).all()
    d['year']=d.date.str[:4].astype(int)
    d['high']=(d[LABEL]>TARGET).astype(int)
    return d.sort_values(['date','site_id']).reset_index(drop=True)


def training():
    d=table(DATA/'train.csv')
    assert d.date.max()<='2024-12-17' and len(d)==20030
    assert d.groupby('site_id').huc8.nunique().max()==1
    return d


def matrix(d):
    x=pd.DataFrame(index=d.index)
    day=pd.to_datetime(d.date).dt.day_of_year
    angle=day*2*np.pi/365.25
    x['temp']=d[T]
    x['ph']=d[PH]
    x['log_ec']=np.log1p(d[EC])
    x['sin'],x['cos']=np.sin(angle),np.cos(angle)
    x['hour']=pd.to_timedelta(d.time).dt.total_seconds()/3600.
    # Raw precipitation in mm. Do not subtract log-transformed values.
    a,b,c,w=(d[k] for k in RAIN)
    for name,v in zip(('r1','r2','r3','r7','day2','day3','day4_7','weighted'),
                      (a,b,c,w,b-a,c-b,w-c,.48*a+.27*b+.18*c+.07*w)):
        x[name]=np.log1p(v.clip(lower=0))
    x['lat']=d.latitude
    x['lon']=d.longitude
    x['log_fnu']=np.log1p(d.fnu) if 'fnu' in d else np.nan
    assert list(x)==COLUMNS
    return x


def fields(mode):
    profile,rain=mode.split('_')
    assert profile in PROFILES+['optical','control'] and rain in ['wet','dry']
    cols=['temp','sin','cos','hour']
    if profile not in ('temp','ec'): cols+=['ph']
    if profile not in ('temp','ph'): cols+=['log_ec']
    if rain=='wet': cols+=COLUMNS[6:14]
    if profile=='map': cols+=['lat','lon']
    if profile=='optical': cols+=['log_fnu']
    return sorted(cols,key=COLUMNS.index)


def readable(d,rain=True):
    ok=d[METER+GEO+(['time']+RAIN if rain else ['time'])].notna().all(axis=1)
    if rain:
        ok &= (d[RAIN].diff(axis=1).iloc[:,1:]>=-1e-7).all(axis=1) & (d[RAIN[0]]>=0)
    return ok


def fit(xt,d,recipe,kind,rounds=None):
    depth,eta,total,half,balance,child=RECIPES[recipe]
    assert xt.index.equals(d.index) and d.year.max()<=2024
    weights=np.ones(len(d))
    if half: weights*=np.exp2((d.year.to_numpy()-d.year.max())/half)
    if balance:
        freq=d.groupby('site_id').site_id.transform('size').to_numpy()
        weights*=np.maximum(1.,freq/12.)**(-balance)
    weights/=weights.mean()
    estimator=XGBClassifier if kind=='c' else XGBRegressor
    model=estimator(max_depth=depth,learning_rate=eta,n_estimators=rounds or total,min_child_weight=child,
                    tree_method='hist',reg_lambda=6,subsample=.86,colsample_bytree=.85,n_jobs=1,
                    random_state=817+depth,max_bin=192)
    y=d.high if kind=='c' else np.log10(1+d[LABEL])
    model.fit(xt,y,sample_weight=weights)
    return model


def predict(model,xx,kind,n=None):
    kwargs={} if n is None else {'iteration_range':(0,n)}
    if kind=='c': return model.predict_proba(xx,**kwargs)[:,1].astype(float)
    return ndtr((model.predict(xx,**kwargs).astype(float)-LOG_THRESHOLD)/.5)


def folds(d):
    """Forward-only. No member of the spatial test basins is present in its fit."""
    for year in [2019,2021,2023]:
        later=d[d.year.isin([year,year+1])]
        earlier=d[d.year<year]
        assert len(later) and earlier.date.max()<later.date.min()
        yield 'time', year, -1, earlier.index, later.index
        for k,(_,test) in enumerate(GroupKFold(4).split(later,groups=later.huc8)):
            vv=later.iloc[test]
            tt=earlier[~earlier.huc8.isin(vv.huc8)]
            assert set(tt.site_id).isdisjoint(vv.site_id) and set(tt.huc8).isdisjoint(vv.huc8)
            yield 'basin', year, k, tt.index, vv.index


def counts(y,p,cut):
    y=np.asarray(y,dtype=bool)
    p=np.asarray(p)
    assert len(p)==len(y) and np.isfinite(p).all()
    a=p>=cut
    tp=int((a&y).sum()); fn=int((~a&y).sum())
    fp=int((a&~y).sum()); tn=int((~a&~y).sum())
    def ratio(n,d): return n/d if d else None
    return dict(n=len(y),positives=tp+fn,alerts=tp+fp,tp=tp,fp=fp,fn=fn,tn=tn,
                accuracy=ratio(tp+tn,len(y)),recall=ratio(tp,tp+fn),precision=ratio(tp,tp+fp),
                specificity=ratio(tn,tn+fp),f1=ratio(2*tp,2*tp+fp+fn),
                auc=roc_auc_score(y,p) if y.any() and (~y).any() else None)


def pretrained(mode):
    lock=json.loads((OUT/'lock.json').read_text())
    spec=lock['models'][mode]
    parts=[]
    for name,w in spec['weights'].items():
        _,kind,n=name.split(':')
        model=(XGBClassifier if kind=='c' else XGBRegressor)(n_jobs=1)
        file=OUT/'models'/f"{mode}-{name.replace(':','-')}.ubj"
        if digest(file)!=lock['hashes'][str(file.relative_to(ROOT))]: raise ValueError('Model file changed')
        model.load_model(file)
        assert list(model.feature_names_in_)==fields(mode)
        parts.append((w,kind,model))
    return spec['cutoff'],parts


def infer(parts,x):
    return sum(w*predict(m,x[list(m.feature_names_in_)],kind) for w,kind,m in parts)
