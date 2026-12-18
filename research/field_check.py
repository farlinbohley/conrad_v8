"""How can a stand-alone device behave? Offline by default, no weather completeness exclusion.

This is retrospective software replay, with separate original and simulated register precision.
No claim of physical sensor efficacy or travel across actual organizations is intended.
"""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from hardware_effect import registry,compare,in_range
from field_model import (DATA,OUT,KEY,T,PH,EC,RAIN,LABEL,table,counts,readable)
from field_release import check
from evaluate import bootstrap
import pandas as pd
import numpy as np

def quantize(d):
    q=d.copy()
    for col,scale in [(T,10),(PH,100),(EC,10),('latitude',1e5),('longitude',1e5)]:
        q[col]=np.sign(q[col])*np.floor(q[col].abs()*scale+.5+1.e-9)/scale
    return q

def grouped_ci(group,d):
    a=d.pred.to_numpy();y=d.high.to_numpy().astype(bool)
    c=pd.DataFrame(np.array([a&y,a&~y,~a&y,~a&~y]).T)
    by=c.groupby(d.huc8.to_numpy()).sum().to_numpy()
    b=len(by)
    if b<3:return []
    rng=np.random.default_rng(28312)
    indices=rng.integers(b,size=(5000,b))
    tp,fp,fn,tn=by[indices].sum(axis=1).T
    with np.errstate(invalid='ignore',divide='ignore'):
        vals=dict(recall=tp/(tp+fn),precision=tp/(tp+fp),accuracy=(tp+tn)/(tp+tn+fp+fn),
                  alert_rate=(tp+fp)/(tp+tn+fp+fn),specificity=tn/(tn+fp))
    out=[]
    for key,v in vals.items():
        if not np.isfinite(v).any():continue
        a,b=np.nanpercentile(v,[2.5,97.5])
        out.append(dict(**group,metric=key,lo95=a,hi95=b,valid_reps=int(np.isfinite(v).sum())))
    return out

def run():
    check()
    sites=registry()
    prior=sites.groupby('site_id').rate.first()
    review=json.loads((OUT/'review.json').read_text())['review']
    details=[]
    for tag in ['archive','transfer','regional_test']:
        raw=table(DATA/(tag+'.csv'))
        if 'match' not in raw:raw['match']='archive'
        m=raw[KEY+['huc8','state_fips','high','match']].copy()
        m['cohort']=tag;m['prior']=m.site_id.map(prior)
        m['known']=m.prior.notna();m['rain_available']=readable(raw)
        for fmt,q in [('archive',raw),('register',quantize(raw))]:
            q=q[in_range(raw)&in_range(q)].copy()
            z=compare(q,sites,'dry',None)
            assert z[['route','map','full']].notna().all().all() and z.station.notna().eq(m.loc[q.index,'known']).all()
            for choice in ['route','map','full']:
                m.loc[q.index,fmt+'_'+choice]=z[choice]
                m.loc[q.index,fmt+'_'+choice+'_std']=z[choice+'_cut']
                k='station' if choice=='route' else choice
                m.loc[q.index,fmt+'_'+choice+'_review']=np.where(z.station.notna()|(choice!='route'),review[k+'_dry'],review['map_dry'])
        details.append(m)
    allrows=pd.concat(details,ignore_index=True)
    assert not allrows.duplicated(KEY).any()
    allrows.to_csv(OUT/'offline_predictions.csv',index=False)
    summaries=[];intervals=[];diffs=[]
    def summarize(tag,scope,g):
        if g.empty:return
        for fmt in ['archive','register']:
            v=g[g[fmt+'_route'].notna()].copy()
            if v.empty:continue
            for method in ['route','map','full']+(['prior'] if v.known.all() else []):
                for band in ['std','review'] if method!='prior' else ['std']:
                    key=fmt+'_'+method
                    if method=='prior':
                        margin=v.prior-.5
                    else:margin=v[key]-v[key+'_'+band]
                    v['pred']=margin.ge(0)
                    group=dict(cohort=tag,scope=scope,precision_source=fmt,method=method,band=band)
                    summaries.append(dict(**group,available=len(g),unscored_positive=int(g.high.sum()-v.high.sum()),
                          profiled_rows=int(v.known.sum()),sites=v.site_id.nunique(),basins=v.huc8.nunique(),**counts(v.high,margin,0.)))
                    if method=='route' and scope in ('all','known','unknown','james','virginia'):
                        intervals.extend(grouped_ci(group,v))
                    if method=='route' and scope=='known':
                        pair=v.assign(prior_cut=.5,candidate=v[key],candidate_cut=v[key+'_'+band])
                        for x in bootstrap(pair,'candidate','prior'):diffs.append(dict(**group,**x))
    for tag,v in allrows.groupby('cohort'):
        for name,mask in [('all',v.high.ge(0)),('known',v.known),('unknown',~v.known),('single_activity',v.match.eq('activity')),
                          ('timestamp',v.match.eq('timestamp')),('virginia',v.state_fips=='51'),('james',v.huc8.str.startswith('020802'))]:
            summarize(tag,name,v[mask])
    for key,mask in [('james',allrows.huc8.str.startswith('020802')),('virginia',allrows.state_fips.eq('51'))]:
        summarize('combined',key,allrows[mask])
    df=pd.DataFrame(summaries)
    df.to_csv(OUT/'offline_metrics.csv',index=False)
    pd.DataFrame(intervals).to_csv(OUT/'offline_intervals.csv',index=False)
    pd.DataFrame(diffs).to_csv(OUT/'offline_vs_history.csv',index=False)
    print(df.query("scope in ['all','james'] and method=='route' and precision_source=='register'")[['cohort','scope','band','available','n','profiled_rows','tp','fp','fn','tn','accuracy','recall','precision']].round(3).to_string(index=False))
if __name__=='__main__':run()
