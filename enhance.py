"""Compare the expanded pool against the core model on identical, pre-2025 folds.

The only 2025+ data opened by the release function are hashes for the frozen evaluation
files. Neither the cross-validation nor the final training uses their observations.
"""
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter
import sys
import json
import numpy as np
import pandas as pd
import train
import context_model as context
from field_model import (EC,PH,T,DATA,OUT,ROOT,KEY,GEO,RECIPES,KINDS,CHECKS,training,
                         table,fields,readable,matrix,fit,predict,counts,digest)
XDIR=OUT/'expanded'
XCV=XDIR/'development'
for f in [XDIR,XCV]:f.mkdir(exist_ok=True,parents=True)
MODES=['full_wet','full_dry','map_wet','map_dry','station_wet','station_dry','temp_wet','temp_dry','ph_wet','ph_dry','ec_wet','ec_dry']
INDEX=KEY+['panel']
WHICH=['high','year','state_fips','huc8','fold']
DTYPE={c:str for c in ['site_id','date','state_fips','huc8']}


def pool_data():
    d=pd.concat([training(),table(DATA/'additional.csv')],ignore_index=True)
    assert d.date.max()<='2024-12-17' and not d.duplicated(KEY).any()
    assert d.groupby('site_id').huc8.nunique().max()==1
    assert len(d)==40294 and d.huc8.nunique()==324
    return d.sort_values(['date','site_id']).reset_index(drop=True)


def core(mode):
    path=OUT/'station'/'lock.json' if mode.startswith('station') else OUT/'lock.json'
    spec=json.loads(path.read_text())['models'][mode]
    cv=pd.read_csv(train.CV/(mode+'.csv.gz'),dtype=DTYPE)
    return cv,spec


def evaluate_fold(a,b,hist,pool,result):
    def candidate(pair):
        recipe,kind=pair
        model=fit(a,hist,recipe,kind)
        return {f'{recipe}:{kind}:{n}':predict(model,b,kind,n)
                for n in sorted(set(CHECKS+(RECIPES[recipe][2],)))}
    for pred in pool.map(candidate,[(name,kind) for name in RECIPES for kind in KINDS]):
        for name,values in pred.items():result[name]=values
    return result


def develop(mode,d,known,pool):
    old,base=core(mode)
    station=mode.startswith('station')
    frame=known if station else d
    frame=frame[readable(frame,mode.endswith('_wet'))].reset_index(drop=True)
    make=context.inputs if station else matrix
    x=make(frame)[base['inputs']]
    results=[]
    target=old[INDEX+WHICH].copy()
    target['block']=2019+(target.year-2019)//2*2
    for (panel,year,k),cells in target.groupby(['panel','block','fold']):
        test=cells[KEY].merge(d,validate='1:1',how='left',on=KEY)
        if station:test=context.add_history(test,d,year)
        assert cells[KEY].reset_index(drop=True).equals(test[KEY].reset_index(drop=True))
        train_rows=frame.year.lt(year)
        if panel=='basin':
            train_rows&=~frame.huc8.isin(test.huc8)
        hist=frame[train_rows]
        if panel=='basin':
            assert set(hist.site_id).isdisjoint(test.site_id) and set(hist.huc8).isdisjoint(test.huc8)
        assert hist.date.max()<test.date.min() and (test.year>=year).all()
        results.append(evaluate_fold(x.loc[hist.index],make(test)[base['inputs']],hist,pool,
                                     cells.drop(columns='block').copy()))
    z=pd.concat(results).sort_index()
    assert z[INDEX+WHICH].equals(old[INDEX+WHICH])
    z.to_csv(XCV/(mode+'.csv.gz'),index=False,compression={'method':'gzip','mtime':0})
    return z


def quality(cv,spec):
    q=[]
    result=[]
    for panel in ['basin','time']:
        rows=cv[cv.panel.eq(panel)].sort_values(KEY).reset_index(drop=True)
        y=rows.high.to_numpy()
        scores=sum(w*rows[name].to_numpy() for name,w in spec['weights'].items())
        groups=list(rows.groupby('huc8').indices.values())
        value=float(train.skill(y,scores[:,None],groups)[0])
        q.append(value)
        result.append(dict(panel=panel,quality=value,**counts(y,scores,spec['cutoff'])))
    return .7*q[0]+.3*q[1],result


def trial(reuse=False):
    start=perf_counter()
    d=pool_data()
    known=context.paired(d)
    profiles=context.profile(d,2025)
    profiles=profiles[profiles.site_id.str.fullmatch('USGS-[0-9]+')]
    profiles.to_csv(XDIR/'sites.csv',index=False,float_format='%.17g')
    with ThreadPoolExecutor(max_workers=4) as pool:
        for mode in MODES:
            path=XCV/(mode+'.csv.gz')
            if not reuse or not path.is_file(): develop(mode,d,known,pool)
            old,ref=core(mode)
            cv=pd.read_csv(path,dtype=DTYPE)
            spec,_=train.select(cv)
            spec['inputs']=ref['inputs']
            frame=known if mode.startswith('station') else d
            frame=frame[readable(frame,mode.endswith('_wet'))].reset_index(drop=True)
            spec['n_train']=len(frame)
            make=context.inputs if mode.startswith('station') else matrix
            x=make(frame)[spec['inputs']]
            for key in spec['weights']:
                recipe,kind,n=key.split(':')
                model=fit(x,frame,recipe,kind,int(n))
                model.save_model(XDIR/f"{mode}-{key.replace(':','-')}.ubj")
            (XDIR/(mode+'.json')).write_text(json.dumps(spec,indent=2)+'\n')
            qb,zb=quality(old,ref);qx,zx=quality(cv,spec)
            print(mode,round(perf_counter()-start,1),'core/added quality %.4f %.4f'%(qb,qx),
                  'expanded',[(r['panel'],round(r['accuracy'],3),round(r['recall'],3),round(r['auc'],3)) for r in zx],flush=True)


def compare():
    rows=[];selected={}
    for mode in MODES:
        old,ref=core(mode)
        cv=pd.read_csv(XCV/(mode+'.csv.gz'),dtype=DTYPE)
        assert cv[INDEX+WHICH].equals(old[INDEX+WHICH])
        spec=json.loads((XDIR/(mode+'.json')).read_text())
        qb,zb=quality(old,ref);qx,zx=quality(cv,spec)
        # A tiny tie favors the original pool (same agency, more readily audited).
        take=qx>qb+.001
        selected[mode]=('expanded',spec) if take else ('core',ref)
        for name,h,rank,result in [('core',ref,qb,zb),('expanded',spec,qx,zx)]:
            for r in result:
                rows.append(dict(mode=mode,pool=name,selected=name==selected[mode][0],development_objective=rank,
                                 cutoff=h['cutoff'],n_train=h['n_train'],**r))
    pd.DataFrame(rows).to_csv(OUT/'comparison.csv',index=False)
    return selected


if __name__=='__main__':
    trial('--reuse' in sys.argv)
    print('Selected on historical data only', {mode:t for mode,(t,_) in compare().items()})
