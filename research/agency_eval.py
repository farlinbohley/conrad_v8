"""Compare transfer without station history and adaptation with earlier local history.
No model from this evaluation is deployed or used to choose a new alert threshold.
"""
from pathlib import Path
import sys,json
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from field_model import ROOT,DATA,OUT,KEY,RAIN,table,digest,matrix,counts
import field_release as shipped
import agency_source as src
from capacity import eligible,share,quota_summary
from regional import local
from season import join,month_profile,make

SEED=261216
REGULAR=['rate','season','combo']
SHIPPED={'us':'full_dry','coords':'map_dry','profile':'station_dry'}
def freeze():
    src.check(src.PLAN);shipped.check()
    files=[src.PLAN,Path(__file__),DATA/'agency_past.csv',DATA/'agency_past_sources.json',OUT/'release.json',OUT/'review.json',
        ROOT/'research/capacity.py',ROOT/'regional/local.py',ROOT/'research/hardware_effect.py',ROOT/'research/field_check.py',
        ROOT/'field_release.py',ROOT/'field_model.py',ROOT/'season.py',ROOT/'context_model.py',DATA/'firmware_sites.csv']
    src.lock(src.METHOD,dict(
        purpose='Research comparison of four U.S. agencies. No device changes and no international use authorization.',
        primary='For each agency, keep a target basin entirely out of the local fit. Require 30 or more earlier valid MPN observations, three sites and two basins in the rest of the agency. Compare season plus the three sensors against season alone. Use the same regularized logistic fits with a shared intercept and earlier regional rather than station centering. Test the untouched 2025–26 MPN observations of those target basins.',
        endpoint='Matched ranking workload in each agency, floor(one third of retained later visits). Split the final tied scores evenly. Pool by summing catches and slots. Estimate change per 100 available follow-ups. Conditional percentile interval, 5000 paired whole-basin resamples within each agency; fixed predictions with no refits. Do not choose agencies by performance.',
        secondary='Also report pure rate, the shipped no-location and coordinate models, standard U.S. cutoffs and the review option, and ordinary cutoffs 0.50 and 0.35 for local rules. For sites with three earlier measurements in the agency apply the unchanged regional comparison and a reconstructed U.S. station profile. Primary comparator for returning sites is earlier station rate. These site IDs are absent from the field lookup. Compare full records and unscored counts. No weather and apply register rounding.',
        exploratory='Additional Lao sensitivity check. The seven recurring stations are already familiar. Withhold one entire site at a time from the earlier local fit. These sites may be hydrologically connected. No claim of independent watersheds, country transfer or new validation in Asia.',
        inputs=src.hashes(files)))
    print('Locked',digest(src.METHOD))

def without_history(past,test,group,year):
    frames=[]
    for block,q in test.groupby(group):
        t=past[past[group]!=block].sort_values(KEY)
        if len(t)<30 or t.site_id.nunique()<3 or t[group].nunique()<2:continue
        assert t.date.max()<q.date.min() and set(t.site_id).isdisjoint(q.site_id)
        assert set(t[group]).isdisjoint(q[group]) and t.date.max()<=f'{year-1}-12-17'
        w=np.exp2((t.year.to_numpy()-(year-1))/6.)
        raw=local.features(t,False)
        center=np.average(raw,axis=0,weights=w)
        x=np.clip(raw-center,-4,4);xt=np.clip(local.features(q,False)-center,-4,4)
        y=t.high.to_numpy()
        out=q[KEY+['high']].copy()
        out['history_n']=len(t);out['training_end']=t.date.max()
        out['rate']=(w@y+.5)/(w.sum()+1.)
        for k,label in [(4,'season'),(7,'combo')]:
            out[label]=local.ridge(x[:,:k],y,w,np.zeros(len(t),dtype=int),xt[:,:k],np.zeros(len(q),dtype=int))[0]
        frames.append(out)
    return pd.concat(frames,ignore_index=True) if frames else pd.DataFrame()

def fit(past,test,policy,lao=False):
    year=2018 if lao else 2025
    assert not past.duplicated(KEY).any() and not test.duplicated(KEY).any()
    if past.empty or test.empty:return pd.DataFrame()
    assert past.date.max()<test.date.min() and past.date.max()<=f'{year-1}-12-17'
    assert len(set(past.ecoli_unit)|set(test.ecoli_unit))==1
    if policy=='other':
        out=without_history(past,test,'site_id' if lao else 'huc8',year)
    else:out=local.apply(past,test,year)
    if out.empty:return out
    d=test.merge(out[KEY],on=KEY,validate='1:1').reset_index(drop=True)
    d['basin']=d.site_id if lao else d.huc8
    for k in RAIN:d[k]=np.nan
    x=matrix(d)
    d['us']=shipped.score('full_dry',x)
    columns=['basin','us']
    if not lao:
        d['coords']=shipped.score('map_dry',x);columns.append('coords')
        if policy=='returning':
            joined=join(d,month_profile(past,year))
            joined['profile']=shipped.score('station_dry',make(joined))
            d=d.merge(joined[KEY+['profile']],on=KEY,validate='1:1')
            columns.append('profile')
    result=out.merge(d[KEY+columns],on=KEY,validate='1:1')
    assert len(out)==len(result) and result[REGULAR+columns].notna().all().all()
    return result

def paired(groups,a,b):
    bank=[];observed=slots=clusters=0
    for _,q in sorted(groups.items()):
        if len(q)<3:continue
        g=[np.asarray(value) for value in q.groupby('basin').indices.values()]
        y=q.high.to_numpy();x=q[a].to_numpy();z=q[b].to_numpy()
        t,k,_=share(y,x,3);c=share(y,z,3)[0]
        observed+=t-c;slots+=k;clusters+=len(g)
        bank.append((g,y,x,z))
    if not slots:return dict(estimate=None,lower=None,upper=None,clusters=clusters,reps=0,slots=slots)
    sims=[];rng=np.random.default_rng(SEED)
    if clusters>=3:
        for _ in range(5000):
            change=total=0
            for g,y,x,z in bank:
                sampled=np.concatenate([g[i] for i in rng.integers(len(g),size=len(g))])
                t,k,_=share(y[sampled],x[sampled],3)
                change+=t-share(y[sampled],z[sampled],3)[0];total+=k
            if total:sims.append(100*change/total)
    lo,hi=np.percentile(sims,[2.5,97.5]) if sims else (None,None)
    return dict(estimate=100*observed/slots,lower=lo,upper=hi,clusters=clusters,reps=len(sims),slots=slots)

def main():
    src.check(src.PLAN);src.check(src.METHOD);shipped.check()
    review=json.loads((OUT/'review.json').read_text())['review']
    sites=pd.read_csv(DATA/'agency_candidates.csv',dtype=str)
    past=table(DATA/'agency_past.csv');later=table(DATA/'agency_test.csv')
    assert set(sites.site_id).isdisjoint(pd.read_csv(DATA/'firmware_sites.csv').site_id)
    assert set(past.activity).isdisjoint(later.activity)
    assert set(later.site_id).issubset(set(sites.site_id)) and set(past.site_id).issubset(set(sites.site_id))
    assert past.date.max()<='2024-12-17' and later.date.min()>='2025-01-01'
    assert set(past.ecoli_unit)|set(later.ecoli_unit)=={'MPN/100ML'}
    coverage=[];scores=[];rank=[];oper=[];changes=[]
    for policy in ['other','returning']:
        groups={}
        for network in list(src.NETWORKS)+(['LAO'] if policy=='other' else []):
            lao=network=='LAO'
            if lao:
                archive,year=local.rows('lao')
                prior=archive[(archive.year<year)&(archive.date<='2017-12-17')].copy()
                hold=archive[archive.year>=year].copy()
                test=hold.copy()
            else:
                prior=eligible(past[past.agency.eq(network)])
                hold=later[later.agency.eq(network)]
                test=eligible(hold)
            q=fit(prior,test,policy,lao)
            info=dict(policy=policy,agency=network)
            summary=dict(**info,prior=len(prior),prior_sites=prior.site_id.nunique(),later=len(hold),valid=len(test),
                total_sites=hold.site_id.nunique(),eligible=len(q),reports_high=int(hold.high.sum()),
                excluded_high=int(hold.high.sum()-(q.high.sum() if len(q) else 0)),sites=q.site_id.nunique() if len(q) else 0,
                clusters=q.basin.nunique() if len(q) else 0)
            coverage.append(summary);print(summary,flush=True)
            if not len(q):continue
            if not lao:groups[network]=q
            scores.append(q.assign(**info))
            methods=REGULAR+[k for k in SHIPPED if k in q.columns]
            for method in methods:
                rank.append(dict(**info,method=method,**quota_summary(q,method,3)))
                levels={'half':.5,'lower':.35} if method in REGULAR else {'standard':shipped.cutoff(SHIPPED[method]),'review':review[SHIPPED[method]]}
                for tag,cut in levels.items():
                    oper.append(dict(**info,method=method,threshold=tag,value=cut,**counts(q.high,q[method],cut)))
            left='combo';right='season' if policy=='other' else 'rate'
            changes.append(dict(**info,left=left,right=right,**paired({network:q},left,right)))
        for left,right in [('combo','season'),('combo','rate'),('combo','us'),('combo','coords')]+([('profile','rate'),('profile','combo')] if policy=='returning' else []):
            changes.append(dict(policy=policy,agency='US_combined',left=left,right=right,**paired(groups,left,right)))
    for suffix,data in [('coverage',coverage),('fixed',oper),('ranking',rank),('paired',changes)]:
        pd.DataFrame(data).to_csv(OUT/('agency_'+suffix+'.csv'),index=False)
    pd.concat(scores,ignore_index=True).to_csv(OUT/'agency_predictions.csv',index=False)

if __name__=='__main__':
    if sys.argv[1]=='freeze':freeze()
    elif sys.argv[1]=='study':main()
    else:raise SystemExit('Use freeze or study.')
