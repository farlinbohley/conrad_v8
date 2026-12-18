"""Geographic stress test for locked V8 plus a separate earlier-local-data comparison.
No Lao results enter device training, the station table, or the U.S. thresholds.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import json
import numpy as np
import pandas as pd
from field_model import ROOT,DATA,OUT,KEY,RAIN,LABEL,T,PH,EC,fields,matrix,counts,digest,predict,XGBClassifier,XGBRegressor
from field_release import check,score,cutoff,LOCK
from train import threshold


def fit_predict(d,valid,wet,exclude):
    cols=fields('full_'+('wet' if wet else 'dry'))
    yhat=pd.Series(index=valid.index,dtype=float)
    panels=list(valid.groupby('site_id')) if exclude else [(None,valid)]
    for site,rows in panels:
        tr=d[d.year<rows.year.min()]
        if exclude:tr=tr[tr.site_id.ne(site)]
        assert tr.date.max()<rows.date.min() and tr.year.max()<=2017
        assert not exclude or set(tr.site_id).isdisjoint(rows.site_id)
        x=matrix(tr)[cols]
        t=matrix(rows)[cols]
        parts=[]
        for kind in ['c','r']:
            model=(XGBClassifier if kind=='c' else XGBRegressor)(n_estimators=85,max_depth=3,
                    learning_rate=.055,reg_lambda=6,min_child_weight=4,subsample=.85,
                    colsample_bytree=.9,n_jobs=1,tree_method='hist',random_state=47)
            model.fit(x,tr.high if kind=='c' else np.log10(1+tr[LABEL]))
            parts.append(predict(model,t,kind))
        yhat.loc[rows.index]=np.mean(parts,axis=0)
    assert yhat.notna().all()
    return yhat


def run():
    check()
    df=pd.read_csv(DATA/'lao.csv')
    gauges=df[RAIN].notna().all(axis=1)
    df['high']=df[LABEL].gt(235).astype(int)
    weekly=df[gauges].copy()
    d=df[df.series!='campaign'].drop(columns=RAIN).merge(pd.read_csv(DATA/'lao_estimates.csv'),on=KEY,validate='1:1')
    assert len(d)==1252 and d[RAIN].notna().all(axis=1).all()
    dev=d[d.year<=2017];val=dev[dev.year>=2015]
    later=d[d.year>=2018]
    assert (len(dev),len(later))==(490,762)
    settings={}
    for wet in [False,True]:
        panels=[]
        for exclude in [True,False]:
            held=pd.concat([fit_predict(dev,sub,wet,exclude) for _,sub in val.groupby('year')]).reindex(val.index)
            panels.append(held.to_numpy())
        settings[str(wet)]=threshold(val.high.to_numpy(),panels)
    spec=dict(count_rule='>235 MPN/100mL only for project comparison',comparison='2018-2021 later visits across seven sites. Refit local models on 2011-17 only. Also exclude each target site in a secondary fit. No US location in any fit.',
            base_release=digest(LOCK),cuts=settings,inputs={p.name:digest(p) for p in [DATA/'lao.csv',DATA/'lao_estimates.csv',Path(__file__)]})
    path=OUT/'lao_protocol.json'
    content=json.dumps(spec,indent=2)+'\n'
    if path.exists():assert content==path.read_text()
    path.write_text(content)
    report=[];details=[]
    def add(scope,sample,method,p,c):
        p=np.asarray(p,dtype=float)
        assert np.isfinite(p).all()
        z=sample[KEY+['series','year','high']].copy()
        z['scope']=scope;z['method']=method;z['score']=p;z['cutoff']=c
        details.append(z)
        report.append(dict(subset=scope,model=method,sites=z.site_id.nunique(),threshold=c,**counts(z.high,p,c)))
    for scope,ds in [('all',df),('campaign',df[df.series=='campaign']),('gauges',weekly),('later',later)]:
        add(scope,ds,'always',np.ones(len(ds)),.5)
        for mode in ['temp_dry','ph_dry','ec_dry','full_dry']+(['full_wet'] if scope in ('gauges','later') else []):
            label=mode if mode!='full_wet' else ('us_gauge' if scope=='gauges' else 'us_nasa')
            add(scope,ds,label,score(mode,matrix(ds)),cutoff(mode))
    prev=dev.groupby('site_id').high.mean()
    add('later',later,'prior_rate',later.site_id.map(prev),.5)
    for wet in [False,True]:
        for exclude in [False,True]:
            name=('excluded_site_' if exclude else 'local_')+('nasa' if wet else 'dry')
            add('later',later,name,fit_predict(d,later,wet,exclude),settings[str(wet)])
    result=pd.DataFrame(report)
    result.to_csv(OUT/'lao_summary.csv',index=False)
    wide=pd.concat(details,ignore_index=True)
    wide.to_csv(OUT/'lao_predictions.csv',index=False)
    by=[dict(site_id=s,model=k,**counts(g.high,g.score,g.cutoff.iloc[0])) for (s,k),g in wide[wide.scope=='later'].groupby(['site_id','method'])]
    pd.DataFrame(by).to_csv(OUT/'lao_by_site.csv',index=False)
    print(result[['subset','model','n','tp','fp','fn','tn','accuracy','recall','specificity','precision','auc']].round(3).to_string(index=False))

if __name__=='__main__':run()
