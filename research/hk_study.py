"""Separate regional sensitivity study. No readings here train or tune the device."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import json
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold
from field_model import (ROOT,DATA,OUT,KEY,LABEL,digest,fit,predict,counts)
from train import threshold

DESIGNS={'calendar':[],'temperature':['temp'],'ph':['temp','ph'],'ec':['temp','ec'],
         'combo':['temp','ph','ec'],'combo_ntu':['temp','ph','ec','ntu']}


def scores(d,subset,columns):
    x=d[['sin','cos']+columns].copy()
    for v in ('ntu','ec'):
        if v in x:x[v]=np.log1p(x[v])
    before=d[d.year<subset.year.min()]
    assert before.date.max()<subset.date.min() and before.year.max()<=2022
    result=pd.DataFrame(index=subset.index)
    for design in ['river','time']:
        yhat=pd.Series(index=subset.index,dtype=float)
        groups=[np.arange(len(subset))] if design=='time' else [ix for _,ix in GroupKFold(4).split(subset,groups=subset.river)]
        for ix in groups:
            valid=subset.iloc[ix]
            hist=before if design=='time' else before[~before.river.isin(valid.river)]
            if design=='river':assert set(hist.site_id).isdisjoint(valid.site_id)
            estimates=[]
            for kind in ['c','r']:
                m=fit(x.loc[hist.index],hist,'balanced',kind,150)
                estimates.append(predict(m,x.loc[valid.index],kind))
            yhat.loc[valid.index]=np.mean(estimates,axis=0)
        assert yhat.notna().all()
        result[design]=yhat
    return result


def run():
    d=pd.read_csv(DATA/'hk_paired.csv').rename(columns={'count':LABEL})
    d['high']=(d[LABEL]>235).astype(int)
    angle=pd.to_datetime(d.date).dt.day_of_year*2*np.pi/365.25
    d['sin']=np.sin(angle);d['cos']=np.cos(angle)
    assert not d.duplicated(KEY).any() and d.groupby('site_id').river.nunique().max()==1
    test=d[d.year>=2023];tr=d[d.year<=2022]
    assert (len(tr),len(test))==(8529,2007)
    dev=d[d.year.between(2019,2022)]
    chosen={}
    for key,columns in DESIGNS.items():
        ss=pd.concat([scores(tr,g,columns) for year,g in dev.groupby('year')]).reindex(dev.index)
        cut=threshold(dev.high.to_numpy(),[ss[design].to_numpy() for design in ['river','time']])
        chosen[key]=dict(cutoff=cut,features=['sin','cos']+columns)
    (OUT/'hk_spec.json').write_text(json.dumps(dict(chosen=chosen,source=digest(DATA/'hk_paired.csv'),
        code=digest(Path(__file__)),years='2010-2022',holdout='2023-2025'),indent=2)+'\n')
    report=[]
    pred=test[KEY+['river','year','high']].copy()
    report.append(dict(design='either',profile='always',cutoff=.5,**counts(test.high,np.ones(len(test)),.5)))
    for key,columns in DESIGNS.items():
        cut=chosen[key]['cutoff']
        p=scores(d,test,columns)
        for design in ['river','time']:
            pred[key+'_'+design]=p[design]
            report.append(dict(design=design,profile=key,cutoff=cut,**counts(test.high,p[design],cut)))
    pred.to_csv(OUT/'hk_predictions.csv',index=False)
    r=pd.DataFrame(report)
    r.to_csv(OUT/'hk_summary.csv',index=False)
    print(r[['design','profile','n','tp','fp','accuracy','recall','specificity','auc']].round(3).to_string(index=False))

if __name__=='__main__':run()
