"""Do seasonal changes at a known station add information beyond its overall history?"""
import json
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter
import numpy as np
import pandas as pd
from field_model import (DATA,OUT,KEY,EC,T,PH,LABEL,fields,fit,readable)
from context_model import HIST,EXTRA,SLOTS,profile,add_history,inputs
from enhance import pool_data,core,quality,evaluate_fold,DTYPE,INDEX,WHICH
from train import select
DIR=OUT/'seasonal'
DIR.mkdir(exist_ok=True)
SEASON=['season_level','season_rate','season_ec','season_ph','season_temp']
DX=['season_d_ec','season_d_ph','season_d_temp']
COLUMNS=SLOTS+SEASON+DX

def month_profile(prior,year):
    ref=profile(prior,year)
    d=prior[(prior.date<=f'{year-1}-12-17')&(prior.year>=year-12)&prior.site_id.isin(ref.site_id)].copy()
    if d.empty:return pd.DataFrame()
    d['log_ec']=np.log1p(d[EC])
    d['log_y']=np.log10(1+d[LABEL])
    d['month']=d.date.str.slice(5,7).astype(int)
    nearby=pd.concat([d.assign(month=1+(d.month+j-1)%12) for j in [-1,0,1]],ignore_index=True)
    g=nearby.groupby(['site_id','month']).agg(n=('high','size'),season_level=('log_y','mean'),season_rate=('high','mean'),
                     season_ec=('log_ec','median'),season_ph=(PH,'median'),season_temp=(T,'median')).reset_index()
    full=ref.merge(pd.DataFrame({'month':np.arange(1,13)}),how='cross').merge(g,on=['site_id','month'],how='left')
    n=full.n.fillna(0)
    for f,name in zip(SEASON,['level','rate','normal_ec','normal_ph','normal_temp']):
        anchor=full[name]
        # Pseudo-observations stabilize small months without using any future measurements.
        smooth=6 if f in SEASON[:2] else 2
        full[f]=(full[f].fillna(anchor)*n+smooth*anchor)/(n+smooth)
        full[f]=full[f].astype(np.float32)
    return full.drop(columns='n')


def join(rows,ref):
    if ref.empty: return pd.DataFrame()
    from field_model import GEO
    xx=rows.drop(columns=GEO).copy()
    xx['month']=xx.date.str.slice(5,7).astype(int)
    return xx.merge(ref,how='inner',on=['site_id','month'],validate='many_to_one')


def make(rows):
    x=inputs(rows)
    x[SEASON]=rows[SEASON]
    for k,prior,v in zip(DX,SEASON[2:],['log_ec','ph','temp']):
        x[k]=x[v]-x[prior]
    assert list(x)==COLUMNS
    return x


def run():
    d=pool_data()
    start=perf_counter()
    refs={year:month_profile(d,year) for year in range(2001,2026)}
    known=pd.concat([join(g,refs[year]) for year,g in d[d.year>=2001].groupby('year')],ignore_index=True)
    known=known.sort_values(KEY).reset_index(drop=True)
    ref=refs[2025]
    ref=ref[ref.site_id.str.fullmatch('USGS-[0-9]+')]
    ref[['site_id','month']+SEASON].to_csv(DIR/'seasons.csv',index=False,float_format='%.9g')
    print('Seasonal history',len(known),len(ref)//12,'USGS profiles',flush=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        for mode in ['station_wet','station_dry']:
            old,base=core(mode)
            frame=known[readable(known,mode.endswith('_wet'))].reset_index(drop=True)
            use=base['inputs']+SEASON+DX
            x=make(frame)[use]
            results=[]
            target=old[INDEX+WHICH].copy()
            target['block']=2019+(target.year-2019)//2*2
            for (panel,year,k),cells in target.groupby(['panel','block','fold']):
                test=cells[KEY].merge(d,validate='1:1',how='left',on=KEY)
                test=join(test,refs[year])
                assert cells[KEY].reset_index(drop=True).equals(test[KEY].reset_index(drop=True))
                train_rows=frame.year.lt(year)
                if panel=='basin':train_rows&=~frame.huc8.isin(test.huc8)
                hist=frame[train_rows]
                if panel=='basin':
                    assert set(hist.site_id).isdisjoint(test.site_id) and set(hist.huc8).isdisjoint(test.huc8)
                assert hist.date.max()<test.date.min() and (test.year>=year).all()
                results.append(evaluate_fold(x.loc[hist.index],make(test)[use],hist,pool,cells.drop(columns='block').copy()))
            path=DIR/(mode+'.csv.gz')
            pd.concat(results).sort_index().to_csv(path,index=False,compression={'method':'gzip','mtime':0})
            cv=pd.read_csv(path,dtype=DTYPE)
            assert cv[INDEX+WHICH].equals(old[INDEX+WHICH])
            spec,_=select(cv)
            spec.update(n_train=len(frame),inputs=use)
            for key in spec['weights']:
                recipe,kind,n=key.split(':')
                model=fit(x,frame,recipe,kind,int(n))
                model.save_model(DIR/f"{mode}-{key.replace(':','-')}.ubj")
            (DIR/(mode+'.json')).write_text(json.dumps(spec,indent=2)+'\n')
            q,z=quality(cv,spec)
            print(mode,round(perf_counter()-start,1),'quality',round(q,5),'seasonal',
                  [(r['panel'],round(r['accuracy'],4),round(r['recall'],4),round(r['auc'],4)) for r in z],flush=True)

if __name__=='__main__':run()
