"""Cross-region study of lagged local history. No coordinates, clock, weather or region flag.

Fit only on US measurements through 2017. Annual station summaries may use *that
station's own earlier records* through 17 December of the prior year. This is
adaptation, not unseen-site generalization. This experimental model is not in live mode.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from concurrent.futures import ThreadPoolExecutor
import json
import numpy as np
import pandas as pd
from field_model import (DATA,OUT,ROOT,T,EC,PH,METER,GEO,KEY,LABEL,RAIN,fields,counts,fit,predict,digest)
from context_model import HIST,EXTRA
from season import month_profile,SEASON,DX
from enhance import pool_data
from train import threshold

EXPERIMENTS={
    'past_only':['sin','cos','log_n','level','rate','spread','last_age','season_level','season_rate'],
    'local_departures':['sin','cos','log_n','level','rate','spread','last_age','season_level','season_rate']+EXTRA+DX,
    'all_meter':['sin','cos','temp','ph','log_ec']+HIST+EXTRA+SEASON+DX
}

def combine(past,rows,year):
    """Compute one profile for the entering year. No current label used as a predictor."""
    assert rows.year.min()>=year
    hist=past[past.date<=f'{year-1}-12-17'].copy()
    if hist.empty:return pd.DataFrame()
    assert hist.year.max()<year
    calendar=month_profile(hist,year)
    if calendar.empty:return pd.DataFrame()
    v=rows[KEY+METER+['year','high',LABEL]].copy()
    v['month']=v.date.str[5:7].astype(int)
    v=v.merge(calendar,on=['site_id','month'],validate='m:1',how='inner').drop(columns=GEO)
    angle=pd.to_datetime(v.date).dt.day_of_year*2*np.pi/365.25
    v['sin']=np.sin(angle);v['cos']=np.cos(angle)
    v['temp']=v[T];v['log_ec']=np.log1p(v[EC])
    for name in ['ec','ph','temp']:
        current=v['log_ec' if name=='ec' else name]
        v['delta_'+name]=current-v['normal_'+name]
        v['season_d_'+name]=current-v['season_'+name]
    assert np.isfinite(v[EXPERIMENTS['all_meter']]).all().all()
    return v


def rolling(d,start):
    return pd.concat([combine(d,v,yr) for yr,v in d[d.year>=start].groupby('year')],ignore_index=True)


def estimator(tr,va,subset):
    assert tr.date.max()<va.date.min() and tr.year.max()<=2017
    cols=EXPERIMENTS[subset]
    parts=[]
    for recipe,kind,rounds in [('balanced','c',150),('balanced','r',150),('small','c',150)]:
        model=fit(tr[cols],tr,recipe,kind,rounds)
        parts.append(predict(model,va[cols],kind))
    return np.mean(parts,axis=0)


def prepare(tag):
    if tag=='lao':
        d=pd.read_csv(DATA/'lao.csv')
        d=d[d.series.ne('campaign')].copy()
    elif tag=='hk':
        d=pd.read_csv(DATA/'hk_paired.csv').rename(columns={'count':LABEL,'ec':EC,'temp':T})
        # Only to reuse the profile aggregation. These constants are deleted before feature creation.
        d['latitude']=d['longitude']=0.
    else:raise KeyError(tag)
    d['high']=d[LABEL].gt(235).astype(int)
    return d


def run():
    us=pool_data().dropna(subset=METER)
    us=us[us.year<=2017].copy()
    dev=rolling(us,2001)
    cuts={}
    for subset in EXPERIMENTS:
        y=[];pred=[]
        for yr in [2013,2014,2015,2016,2017]:
            train=dev[dev.year<yr]
            valid=dev[dev.year.eq(yr)]
            y.append(valid.high.to_numpy());pred.append(estimator(train,valid,subset))
        p=np.concatenate(pred);a=np.concatenate(y)
        cuts[subset]=threshold(a,[p,p])
    print('US forward development',len(dev),cuts,flush=True)
    summary=[];details=[]
    def test(tag,policy,frame):
        f=frame[KEY+['year','high']].copy()
        f['region']=tag;f['policy']=policy
        for name in ['all_flag','earlier_rate']+list(EXPERIMENTS):
            if name=='all_flag':p=np.ones(len(f))
            elif name=='earlier_rate':p=frame.rate.to_numpy()
            else:p=estimator(dev,frame,name)
            cut=cuts.get(name,.5)
            f[name]=p
            summary.append(dict(region=tag,policy=policy,model=name,sites=f.site_id.nunique(),cutoff=cut,**counts(f.high,p,cut)))
        details.append(f)
    for tag in ['lao','hk']:
        d=prepare(tag)
        if tag=='hk':d=d[d.year<=2025].copy()
        test(tag,'fixed_2017',combine(d,d[d.year>=2018],2018))
        # A yearly update from previously published visits, never the target year.
        test(tag,'annual',rolling(d,2018))
    out=pd.DataFrame(summary)
    out.to_csv(OUT/'history_transfer.csv',index=False)
    pd.concat(details).to_csv(OUT/'history_transfer_predictions.csv',index=False)
    print(out[['region','policy','model','n','tp','fp','fn','tn','accuracy','recall','specificity','auc']].round(3).to_string(index=False))

if __name__=='__main__':run()
