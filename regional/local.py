"""Exploratory regional validation. Each model is fit anew on a region's own earlier records."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
from scipy.special import expit,logit
from sklearn.metrics import roc_auc_score
from field_model import (DATA,OUT,LABEL,T,EC,PH,KEY,counts,table,digest)
from evaluate import bootstrap

NAMES=['rate','season','combo','optical']
K=[0,4,7,8]
TEMP=5.
RIDGE=3.

def same_range(d):
    return d[T].between(0,45)&d[PH].between(2,12)&d[EC].ge(1)&d[EC].lt(2000)

def features(d,extra):
    phase=pd.to_datetime(d.date).dt.day_of_year.to_numpy()*2*np.pi/365.25
    x=[np.sin(phase),np.cos(phase),np.sin(2*phase),np.cos(2*phase),
       d[T].to_numpy()/TEMP,d[PH].to_numpy()/.5,np.log1p(d[EC].to_numpy())/.35]
    if extra:x.append(np.log1p(d.ntu.to_numpy()))
    return np.column_stack(x)

def ridge(x,y,w,group,validation,vgroup):
    # Eliminate the diagonal block of station intercepts. Complexity is linear in station count.
    n,k=group.max()+1,x.shape[1]
    beta=np.zeros(k)
    def pool(t):return np.bincount(group,weights=t,minlength=n)
    def block(t):return np.column_stack([pool(t*x[:,i]) for i in range(k)])
    s=logit((.5+pool(w*y))/(1.+pool(w)))
    I=RIDGE*np.eye(k)
    def objective(a,b):
        z=a[group]+x@b
        return np.sum(w*(np.logaddexp(0,z)-y*z))+np.sum(np.logaddexp(0,a)-.5*a)+.5*RIDGE*(b@b)
    for iteration in range(60):
        u=expit(s)
        p=expit(s[group]+x@beta)
        v=w*p*(1-p);e=w*(y-p)
        g=pool(e)+.5-u;h=pool(v)+u*(1-u)
        ab=block(v)
        gb=x.T@e-RIDGE*beta
        hb=x.T@(v[:,None]*x)+I
        correction=ab/h[:,None]
        db=np.linalg.solve(hb-ab.T@correction,gb-correction.T@g)
        da=(g-ab@db)/h
        scale=1.
        if max(abs(da).max(),abs(db).max())<1e-9:break
        ref=objective(s,beta)
        while objective(s+scale*da,beta+scale*db)>ref+1.e-9 and scale>1e-5:scale*=.5
        if scale<=1e-5:raise AssertionError('IRLS step failed')
        s+=scale*da;beta+=scale*db
    else:raise AssertionError('IRLS did not converge')
    return expit(s[vgroup]+validation@beta),s,beta

def apply(past,later,year,optical=False,weights=None):
    fit=past[(past.date<=f'{year-1}-12-17')&(past.year>=year-12)&same_range(past)]
    if optical:fit=fit[fit.ntu.ge(0)]
    fit=fit[fit.groupby('site_id').date.transform('size').ge(3)].sort_values(KEY)
    ids=sorted(fit.site_id.unique());positions={s:k for k,s in enumerate(ids)}
    test=later[same_range(later)&later.site_id.isin(ids)].copy()
    if optical:test=test[test.ntu.ge(0)].copy()
    if test.empty:return pd.DataFrame()
    assert fit.date.max()<test.date.min() and test.year.min()>=year
    assert not fit.duplicated(KEY).any()
    g=fit.site_id.map(positions).to_numpy()
    vg=test.site_id.map(positions).to_numpy()
    y=fit.high.to_numpy()
    w=np.exp2((fit.year.to_numpy()-(year-1))/6.)
    raw=features(fit,optical);xt=features(test,optical)
    agg=lambda v:np.bincount(g,weights=w*v)
    mass=agg(1.)
    center=np.column_stack([agg(z)/mass for z in raw.T])
    scaled=np.clip(raw-center[g],-4,4);other=np.clip(xt-center[vg],-4,4)
    rate=(agg(y)+.5)/(mass+1.)
    out=test[['site_id','date','high']].copy()
    out['rate']=rate[vg]
    out['training_end']=fit.date.max()
    out['history_n']=np.bincount(g)[vg]
    for k,model in zip(K[1:],NAMES[1:]):
        if k>raw.shape[1]:continue
        out[model],a,b=ridge(scaled[:,:k],y,w,g,other[:,:k],vg)
        if weights is not None:weights[model]={'year':year,'intercept':a.tolist(),'slope':b.tolist(),'sites':ids,'center':center[:,:k].tolist()}
    return out

def rows(tag):
    if tag=='lao':
        d=pd.read_csv(DATA/'lao.csv')
        d=d[d.series.ne('campaign')].copy()
        start=2018
    elif tag=='hk':
        d=pd.read_csv(DATA/'hk_paired.csv').rename(columns={'count':LABEL,'temp':T,'ec':EC})
        start=2023
    else:
        start=2025
        if tag=='archive':
            a=pd.concat([table(DATA/'train.csv'),table(DATA/'additional.csv')])
            b=table(DATA/'archive.csv')
        else:
            a=table(DATA/('regional_'+('pilot' if tag=='transfer' else 'history')+'.csv'))
            b=table(DATA/(tag+'.csv'))
        d=pd.concat([a[a.site_id.isin(b.site_id)],b],ignore_index=True)
    d['high']=d[LABEL].gt(235).astype(int)
    d['year']=d.date.str[:4].astype(int)
    assert not d.duplicated(KEY).any()
    return d.sort_values(KEY),start

def within(q):
    data=[]
    for site,g in q.groupby('site_id'):
        p=int(g.high.sum())
        if min(p,len(g)-p)<3:continue
        data.append(dict(site_id=site,visits=len(g),positive=p,**{m:roc_auc_score(g.high,g[m]) for m in NAMES if m in g}))
    return pd.DataFrame(data)

def run():
    summary=[];details=[];intervals=[];by_site=[]
    for tag in ['lao','hk','archive','transfer','regional_test']:
        d,start=rows(tag)
        later=d[d.year.ge(start)]
        designs=['frozen','annual'] if tag in ('lao','hk') else ['frozen']
        for optical in ([False,True] if tag in ('lao','hk') else [False]):
            for design in designs:
                jobs=[(start,later)] if design=='frozen' else list(later.groupby('year'))
                q=pd.concat([apply(d,test,y,optical) for y,test in jobs],ignore_index=True)
                q=q.sort_values(KEY)
                info=dict(region=tag,policy=design,subset='has_ntu' if optical else 'range')
                details.append(q.assign(**info))
                sites=within(q)
                if len(sites):by_site.append(sites.assign(**info))
                modes=[x for x in NAMES if x in q]
                flag=q.high.eq(1).sum()
                # Match each pair of policies on the same scored visits.
                for cut in [.5,.35]:
                    for model in modes:
                        q[model+'_cut']=cut
                        s=counts(q.high,q[model],cut)
                        summary.append(dict(**info,method=model,cut=cut,available=len(later),sites=q.site_id.nunique(),
                            within_sites=len(sites),within_auc=sites[model].mean() if len(sites) else None,
                            brier=np.mean((q.high-q[model])**2),**s))
                    q['huc8']=q.site_id  # this bootstrap intentionally resamples stations, not basins
                    for left,right in [('combo','rate'),('combo','season')]+([('optical','combo')] if optical else []):
                        tmp=bootstrap(q,left,right)
                        for v in tmp:
                            v['stations']=v.pop('basins')
                            intervals.append(dict(**info,cut=cut,**v))
                assert flag<=len(q)
    df=pd.DataFrame(summary)
    for name,frame in [('summary',df),('predictions',pd.concat(details)),('by_station',pd.concat(by_site)),('paired',pd.DataFrame(intervals))]:
        frame.to_csv(OUT/('local_'+name+'.csv'),index=False)
    print(df.query("policy=='frozen' and subset=='range' and cut==.5")[['region','method','sites','n','tp','fp','fn','accuracy','recall','auc','within_auc','brier']].round(3).to_string(index=False))

if __name__=='__main__':run()
