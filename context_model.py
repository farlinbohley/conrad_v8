"""Known-station model. At least three earlier published-archive results are required.
Calendar-year summaries always stop on 17 December of the preceding year or earlier.
"""
from pathlib import Path
import json
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold

from field_model import (DATA, OUT, ROOT, LABEL, KEY, EC, PH, T, GEO, RAIN, COLUMNS, KINDS,
                         RECIPES, CHECKS, fields, matrix, readable, training, fit, predict, digest, table)
from train import select

HIST = ['log_n','level','rate','normal_ec','normal_ph','normal_temp','spread','last_age']
EXTRA = ['delta_ec','delta_ph','delta_temp']
SLOTS = COLUMNS + HIST + EXTRA
CV=OUT/'development'


def profile(prior, year):
    d=prior[(prior.date<=f'{year-1}-12-17') & (prior.year>=year-12)].copy()
    if d.empty: return pd.DataFrame(columns=['site_id']+GEO+HIST)
    assert d.year.max()<year and d.date.max()<='2024-12-17'
    d['log_ec']=np.log1p(d[EC])
    d['log_y']=np.log10(1+d[LABEL])
    d['w']=np.exp2((d.year-(year-1))/6.)
    d['wy']=d.log_y*d.w
    d['wp']=d.high*d.w
    g=d.groupby('site_id',sort=True)
    ref=g.agg(n=('high','size'),weight=('w','sum'),total=('wy','sum'),hits=('wp','sum'),
              normal_ec=('log_ec','median'),normal_ph=(PH,'median'),normal_temp=(T,'median'),
              latitude=('latitude','last'),longitude=('longitude','last'),last=('year','max'),
              spread=('log_y','std')).reset_index()
    ref=ref[ref.n.ge(3)].dropna().copy()
    ref['level']=ref.total/ref.weight
    ref['rate']=ref.hits/ref.weight
    ref['log_n']=np.log1p(ref.n)
    ref['last_age']=year-ref['last']
    return ref[['site_id']+GEO+HIST]


def add_history(rows,prior,year):
    prof=profile(prior,year)
    if prof.empty:return pd.DataFrame()
    assert rows.year.min()>=year
    # Use the saved station coordinates, exactly as on the offline device.
    out=rows.drop(columns=GEO).merge(prof,on='site_id',validate='many_to_one',how='inner')
    return out


def inputs(d):
    x=matrix(d)
    x[HIST]=d[HIST]
    for v in ['ec','ph','temp']:
        x['delta_'+v]=x['log_ec' if v=='ec' else v]-x['normal_'+v]
    assert list(x)==SLOTS
    return x


def paired(d):
    parts=[add_history(rows,d,year) for year,rows in d.groupby('year') if year>=2001]
    return pd.concat(parts,ignore_index=True).sort_values(KEY).reset_index(drop=True)


def train_station(d,directory):
    directory.mkdir(parents=True,exist_ok=True)
    known=paired(d)
    config={}; scores=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for suffix in ('wet','dry'):
            mode='station_'+suffix
            f=fields('map_'+suffix)+HIST+EXTRA
            matched=known[readable(known,suffix=='wet')].reset_index(drop=True)
            full=inputs(matched)[f]
            trials=[]
            for year in [2019,2021,2023]:
                later=d[d.year.isin([year,year+1]) & readable(d,suffix=='wet')]
                # No first-year updates for the second year in a two-year test block.
                valid=add_history(later,d,year)
                earlier=matched[matched.year<year]
                assert earlier.date.max()<valid.date.min() and (valid.last_age>=1).all()
                xx=inputs(valid)[f]
                panels=[('time',-1,earlier.index,valid.index)]
                for k,(_,ix) in enumerate(GroupKFold(4).split(valid,groups=valid.huc8)):
                    keep=~earlier.huc8.isin(valid.loc[ix,'huc8'])
                    assert set(earlier[keep].site_id).isdisjoint(valid.loc[ix,'site_id'])
                    panels.append(('basin',k,earlier.index[keep],ix))
                for panel,k,tr,va in panels:
                    res=valid.loc[va,KEY+['high','state_fips','huc8','year']].copy()
                    res['panel'],res['fold']=panel,k
                    history=earlier.loc[tr]
                    a,b=full.loc[tr],xx.loc[va]
                    def task(pair):
                        fam,kind=pair
                        m=fit(a,history,fam,kind)
                        return {f'{fam}:{kind}:{n}':predict(m,b,kind,n)
                                for n in sorted(set(CHECKS+(RECIPES[fam][2],)))}
                    for values in pool.map(task,[(fam,kd) for fam in RECIPES for kd in KINDS]):
                        for name,p in values.items(): res[name]=p
                    trials.append(res)
            cv=pd.concat(trials,ignore_index=True)
            cv.to_csv(CV/(mode+'.csv.gz'),index=False,compression={'method':'gzip','mtime':0})
            spec,validation=select(cv)
            spec.update(inputs=f,n_train=len(matched))
            print(mode,spec['weights'],spec['cutoff'],[(a['panel'],a['n'],round(a['accuracy'],3),round(a['recall'],3),round(a['auc'],3)) for a in validation if a['period']=='all'],flush=True)
            config[mode]=spec
            scores.extend(dict(mode=mode,cutoff=spec['cutoff'],**r) for r in validation)
            for key in spec['weights']:
                fam,kind,n=key.split(':')
                model=fit(full,matched,fam,kind,int(n))
                dest=directory/f"{mode}-{key.replace(':','-')}.ubj"
                model.save_model(dest)
    return config,scores


def run(data):
    directory=OUT/'station'
    d=table(DATA/data)
    assert d.date.max()<='2024-12-17' and d.groupby('site_id').huc8.nunique().max()==1
    config,scores=train_station(d,directory)
    profiles=profile(d,2025)
    profiles=profiles[profiles.site_id.str.fullmatch('USGS-[0-9]+')]
    profiles.to_csv(directory/'sites.csv',index=False,float_format='%.17g')
    pd.DataFrame(scores).to_csv(directory/'validation.csv',index=False)
    files=[DATA/data,ROOT/'context_model.py',directory/'sites.csv',directory/'validation.csv']
    files.extend(directory/f"{mode}-{k.replace(':','-')}.ubj" for mode,s in config.items() for k in s['weights'])
    (directory/'lock.json').write_text(json.dumps(dict(models=config,hashes={str(p.relative_to(ROOT)):digest(p) for p in files}),indent=2)+'\n')


if __name__=='__main__':
    import sys
    run(sys.argv[1] if len(sys.argv)>1 else 'train.csv')
