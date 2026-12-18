"""Matched follow-up counts with tied scores sharing the last slots equally.

This is a retrospective ranking diagnostic. The quota would require seeing all
the candidate visits. Never use it to set a live threshold after the fact.
"""
from pathlib import Path
import json,sys
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from field_model import ROOT,OUT,KEY,DATA,LABEL,RAIN,digest,counts,table
from field_release import score,cutoff,check
from regional import local
from reserve_sites import PLAN,RULES,verify,check_methods,save
from field_check import quantize
from hardware_effect import in_range
from season import month_profile,join,make

METHODS=['rate','season','combo']
US=METHODS+['v8','blend']
COLUMNS=['site_id','date','water_temp_c','ph','specific_conductance_us_cm',LABEL,'ecoli_unit']
def eligible(d):
    q=quantize(d[in_range(d)])
    return q[in_range(q)].reset_index(drop=True)

def freeze():
    verify();check()
    files=[PLAN,ROOT/'research/capacity.py',DATA/'reserve_past.csv',DATA/'reserve_past_sources.json',
           ROOT/'field_release.py',ROOT/'field_model.py',ROOT/'season.py',ROOT/'context_model.py',
           ROOT/'research/hardware_effect.py',ROOT/'research/field_check.py']
    plan=dict(title='Third Virginia study. Research ranking only.',
        primary='Among 2025–26 retained visits to sites with at least three valid earlier CFU/100 mL station-days, compare the existing Regional audit combo vs its historical-rate control on the same records. Freeze through 17 Dec 2024. No annual updating, time-of-day, coordinates or rain in the regional methods. Round eligible Virginia historical and later meter values to the supported resolution. The shared research event is strictly >235 per 100 mL. Selection cannot use labels.',
        endpoint='Count of elevated visits among the highest scoring floor(n/3) visits in the entire retained later cohort. Split ties evenly at the quota (expected count). Compare gain over historical rate. Two-sided 95% paired bootstrap interval for that difference per 100 slots by HUC8 with 5000 resamples, recomputing the quota. Retrospective ranking only, no contemporaneous capacity or field-performance claim.',
        secondary='Also one sixth and one half, by calendar year and calendar quarter, a quota within each year-month, AUROC, and ordinary fixed cutoffs. Flags from local models at 0.50 and 0.35. V8 station model with only the same historical records at the published standard and review cutoffs. Separate exploratory hybrid fixed at a 50/50 average of V8 and the local combo for ranking only. No threshold search. No coefficients or station entries from this follow-up are included in the device.',
        comparison='Use the same ranking diagnostic retrospectively on James and previous Virginia records restricted to CFU/100 mL and on the public Laos example at the original file precision using pre-2018 local histories. Do not apply V8 geography abroad. The previous cohorts have been examined and are exploratory. Report coverage, seasons and failures, even when the simple control wins.',
        inputs={str(p.relative_to(ROOT)):digest(p) for p in files})
    save(RULES,json.dumps(plan,indent=2,ensure_ascii=False)+'\n')
    print('Fixed methods',digest(RULES))

def share(y,score,denominator):
    y=np.asarray(y,dtype=int);x=np.asarray(score,dtype=float)
    assert np.isfinite(x).all() and len(x)==len(y)
    n=len(x);quota=n//denominator
    if not quota:return 0.,0,0
    at=np.partition(x,n-quota)[n-quota]
    chosen=x>at;tied=x==at
    tp=y[chosen].sum()+y[tied].mean()*(quota-chosen.sum())
    return float(tp),quota,int(tied.sum())

def quota_summary(q,name,div):
    y=q.high.to_numpy()
    tp,k,ties=share(y,q[name],div)
    return dict(n=len(q),events=int(y.sum()),sites=q.site_id.nunique(),slots=k,
          caught=tp,missed=float(y.sum()-tp),false=k-tp,tied=ties,
          recall=tp/y.sum() if y.sum() else np.nan,precision=tp/k if k else np.nan,
          auc=roc_auc_score(y,q[name]) if len(set(y))>1 else np.nan)

def resample(q,geo,name,control):
    y=q.high.to_numpy();x=q[name].to_numpy();z=q[control].to_numpy()
    groups=[np.asarray(v) for v in q.groupby(geo).indices.values()]
    assert len(groups)>=3
    rng=np.random.default_rng(33719)
    estimates=[]
    for idx in rng.integers(len(groups),size=(5000,len(groups))):
        take=np.concatenate([groups[k] for k in idx])
        p,k,_=share(y[take],x[take],3)
        b,_,_=share(y[take],z[take],3)
        if k:estimates.append(100*(p-b)/k)
    a,b=np.percentile(estimates,[2.5,97.5])
    return dict(left=name,right=control,cluster=geo,clusters=len(groups),reps=len(estimates),
        difference_per_100=100*(share(y,x,3)[0]-share(y,z,3)[0])/(len(y)//3),lo95=a,hi95=b)

def assemble(tag):
    if tag=='lao':
        past,year=local.rows(tag)
        test=past[past.year.ge(year)].copy()
        past=past[past.year.lt(year)].copy()
        raw=test;hold=test
    else:
        year=2025
        past=table(DATA/(tag+'_past.csv'))
        past=eligible(past[past.ecoli_unit.eq('CFU/100ML')])
        raw=table(DATA/(tag+'_test.csv'))
        hold=raw[raw.ecoli_unit.eq('CFU/100ML')]
        test=eligible(hold)
        for c in RAIN:test[c]=np.nan
    assert past.date.max()<test.date.min() and len(set(past.ecoli_unit)|set(test.ecoli_unit))==1
    q=local.apply(past,test,year)
    if tag!='lao':
        x=join(test,month_profile(past,year))
        x['v8']=score('station_dry',make(x))
        assert len(x)==len(q)
        q=q.merge(x[KEY+['huc8','v8']],on=KEY,validate='1:1')
        q['blend']=.5*q.v8+.5*q.combo
    q['year']=q.date.str[:4]
    q['quarter']='Q'+((q.date.str[5:7].astype(int)-1)//3+1).astype(str)
    q['month']=q.date.str[:7]
    avail=dict(region=tag,unit=hold.ecoli_unit.iat[0],earlier=len(past),later=len(hold),
        eligible_meters=len(test),matched=len(q),elevated=int(hold.high.sum()),excluded_high=int(hold.high.sum()-q.high.sum()),
        all_sites=hold.site_id.nunique(),matched_sites=q.site_id.nunique(),
        basins=q.huc8.nunique() if 'huc8' in q else None)
    if tag=='reserve':
        ledger=json.loads((DATA/'reserve_test_sources.json').read_text())
        assert ledger['cfu_station_days']==len(raw)
        avail['before_unit']=ledger['eligible_before_unit']
        pd.concat([past,test])[COLUMNS].sort_values(KEY).to_csv(ROOT/'regional/example_virginia.csv',index=False)
    return q,avail

def run(tags):
    check_methods();check()
    summary=[];paired=[];details=[];coverage=[];fixed=[];sites=[]
    cut=json.loads((OUT/'review.json').read_text())['review']['station_dry']
    for tag in tags:
        q,info=assemble(tag)
        details.append(q.assign(region=tag));coverage.append(info)
        methods=METHODS if tag=='lao' else US
        for m in methods:
            levels=[.50,.35] if m in METHODS else [cutoff('station_dry'),cut] if m=='v8' else []
            for level in levels:fixed.append(dict(region=tag,method=m,cut=level,**counts(q.high,q[m],level)))
            for group,data in [('all',q),*list(q.groupby('year')),*list(q.groupby('quarter'))]:
                for denominator in ([6,3,2] if group=='all' else [3]):
                    summary.append(dict(region=tag,group=group,denominator=denominator,method=m,**quota_summary(data,m,denominator)))
            parts=[share(v.high,v[m],3) for _,v in q.groupby('month')]
            tp=sum(a for a,b,c in parts);k=sum(b for a,b,c in parts)
            summary.append(dict(region=tag,group='within_month',denominator=3,method=m,n=len(q),events=q.high.sum(),sites=q.site_id.nunique(),
                    slots=k,caught=tp,missed=q.high.sum()-tp,false=k-tp,precision=tp/k,recall=tp/q.high.sum()))
            for station,v in q.groupby('site_id'):
                sites.append(dict(region=tag,station=station,method=m,**quota_summary(v,m,3)))
        for a,b in [('combo','rate'),('combo','season')]+([] if tag=='lao' else [('v8','rate'),('blend','v8'),('blend','combo')]):
            geo='site_id' if tag=='lao' else 'huc8'
            paired.append(dict(region=tag,**resample(q,geo,a,b)))
        print(info,flush=True)
    d=pd.DataFrame(summary)
    suffix='' if 'reserve' in tags else '_dev'
    for k,frame in [('summary',d),('paired',pd.DataFrame(paired)),('fixed',pd.DataFrame(fixed)),('by_site',pd.DataFrame(sites)),
                    ('coverage',pd.DataFrame(coverage)),('predictions',pd.concat(details,ignore_index=True))]:
        frame.to_csv(OUT/('capacity_'+k+suffix+'.csv'),index=False)
    print(d[d.group.eq('all')&d.denominator.eq(3)][['region','method','n','events','slots','caught','missed','false','auc']].round(3).to_string(index=False))
if __name__=='__main__':
    if 'freeze' in sys.argv:freeze()
    if 'dev' in sys.argv:run(['lao','james','virginia'])
    if 'study' in sys.argv:run(['reserve','lao','james','virginia'])
