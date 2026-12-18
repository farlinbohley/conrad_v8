"""V8.1 optional support for inexpensive probes at known U.S. stations. Separate from V8.0."""
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
import sys,json
import pandas as pd
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from field_model import ROOT,DATA,OUT,KEY,fit,predict,readable,counts,digest,XGBClassifier,XGBRegressor,fields
from field_release import check,LOCK
from enhance import pool_data,core,INDEX,WHICH
from season import COLUMNS,HIST,SEASON,DX,month_profile,join,make
from train import threshold
HERE=OUT/'compact'
NEW=['s_'+p+'_'+w for p in ('temp','ph','ec') for w in ('dry','wet')]
REPORT_ONLY=['s_baseline_dry','s_baseline_wet','s_combo_dry','s_combo_wet']
SPEC=HERE/'lock.json'

def features(profile,suf):
    allowed=['lat','lon','log_n','level','rate','spread','last_age','season_level','season_rate','hour','sin','cos']
    if suf=='wet':allowed+=COLUMNS[6:14]
    if profile!='baseline':
        sensors=['temp']
        if profile in ('combo','ph'):sensors+=['ph']
        if profile in ('combo','ec'):sensors+=['ec']
        for x in sensors:allowed+=['log_ec' if x=='ec' else x,'normal_'+x,'delta_'+x,'season_'+x,'season_d_'+x]
    return [k for k in COLUMNS if k in allowed]

def fit_pair(x,d,xt):
    return sum(.5*predict(fit(x,d,'small',k,150),xt,k) for k in ('c','r'))

def develop():
    check();HERE.mkdir(exist_ok=True)
    all_claims={};scores=[];folds=[]
    d=pool_data()
    refs={y:month_profile(d,y) for y in range(2001,2026)}
    rows=pd.concat([join(g,refs[yr]) for yr,g in d[d.year>=2001].groupby('year')],ignore_index=True)
    rows=rows.sort_values(KEY).reset_index(drop=True)
    for suffix in ['dry','wet']:
        df=rows[readable(rows,suffix=='wet')].reset_index(drop=True)
        x=make(df)
        old,_=core('station_'+suffix)
        target=old[INDEX+WHICH].copy()
        target['block']=2019+(target.year-2019)//2*2
        methods={mode:features(mode.split('_')[1],suffix) for mode in NEW+REPORT_ONLY if mode.endswith(suffix)}
        out=[]
        with ThreadPoolExecutor(max_workers=4) as pool:
            for (panel,yr,k),cells in target.groupby(['panel','block','fold']):
                valid=join(cells[KEY].merge(d,how='left',on=KEY,validate='1:1'),refs[yr])
                assert cells[KEY].reset_index(drop=True).equals(valid[KEY].reset_index(drop=True))
                choose=df.year.lt(yr)
                if panel=='basin':choose&=~df.huc8.isin(valid.huc8)
                hist=df[choose]
                assert hist.date.max()<valid.date.min()
                if panel=='basin':assert set(hist.huc8).isdisjoint(valid.huc8) and set(hist.site_id).isdisjoint(valid.site_id)
                xt=make(valid)
                tasks={mode:pool.submit(fit_pair,x.loc[hist.index,cols],hist,xt[cols]) for mode,cols in methods.items()}
                temp=cells.copy()
                for k,q in tasks.items():temp[k]=q.result()
                out.append(temp)
        oof=pd.concat(out).sort_index()
        folds.append(oof.assign(weather=suffix))
        assert oof[INDEX+WHICH].equals(old[INDEX+WHICH])
        for mode,cols in methods.items():
            groups=[oof[oof.panel==p].sort_values(KEY) for p in ['basin','time']]
            assert groups[0][KEY].reset_index(drop=True).equals(groups[1][KEY].reset_index(drop=True))
            target_y=groups[0].high.to_numpy()
            std=threshold(target_y,[g[mode].to_numpy() for g in groups])
            positive=[np.sort(g.loc[g.high.eq(1),mode].to_numpy()) for g in groups]
            low=min(std,np.floor(1000*min(p[len(p)-int(np.ceil(.85*len(p)))] for p in positive))/1000.)
            for p,g in zip(['basin','time'],groups):
                for tag,cut in [('standard',std),('review',low)]:
                    stats=counts(g.high,g[mode],cut)
                    assert stats['recall']>=(.8 if tag=='standard' else .85)-1.e-12
                    scores.append(dict(model=mode,panel=p,band=tag,cut=cut,**stats))
            files={}
            for kind in ['c','r']:
                m=fit(x[cols],df,'small',kind,150)
                path=HERE/(mode+'-'+kind+'.ubj')
                m.save_model(path)
                files[kind]=digest(path)
            all_claims[mode]=dict(inputs=cols,n_train=len(df),cutoff=std,review=low,files=files)
            print(mode,len(df),std,low,flush=True)
    results=pd.DataFrame(scores)
    results.to_csv(HERE/'development.csv',index=False)
    pd.concat(folds).to_csv(HERE/'folds.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    obj=dict(base=digest(LOCK),extension='Affordable probes at exact listed stations only. Baseline and small combo heads are research comparators only.',
             model_recipe='equal-weight 150-round small classifier and 150-round small log regressor, identical historical development folds to V8.0',
             inputs={str(p.relative_to(ROOT)):digest(p) for p in [Path(__file__),HERE/'development.csv',HERE/'folds.csv.gz']},
             models=all_claims)
    text=json.dumps(obj,indent=2)+'\n'
    if SPEC.exists() and SPEC.read_text()!=text:raise ValueError('Do not modify locked extension')
    SPEC.write_text(text)
    print(results.query("panel=='basin' and band=='standard'")[['model','n','accuracy','recall','precision','auc']].round(3).to_string(index=False))

@lru_cache(None)
def get_config():
    spec=json.loads(SPEC.read_text())
    assert spec['base']==digest(LOCK)
    for nm,h in spec['inputs'].items():assert digest(ROOT/nm)==h
    return spec['models']

@lru_cache(None)
def members(mode):
    spec=get_config()[mode]
    items=[]
    for kind,h in spec['files'].items():
        path=HERE/(mode+'-'+kind+'.ubj')
        assert digest(path)==h
        m=(XGBClassifier if kind=='c' else XGBRegressor)(n_jobs=1)
        m.load_model(path)
        assert list(m.feature_names_in_)==spec['inputs']
        items.append((.5,kind,m))
    return items

def predict_compact(mode,x):
    cols=get_config()[mode]['inputs']
    xx=x[cols]
    assert np.isfinite(xx.to_numpy()).all()
    return sum(w*predict(m,xx,k) for w,k,m in members(mode))

if __name__=='__main__':develop()
