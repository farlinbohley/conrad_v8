"""Compare sensor combinations on the same visits with equal follow-up capacity.

No outcome-based choice of probe, threshold or new deployment model. Keep the
published eligibility criteria in each study. Compare all four options on
exactly the same eligible visits and with the same workload within each group.
"""
from pathlib import Path
import sys
import numpy as np
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from field_model import DATA,OUT,KEY,PH,EC,RAIN,counts,table
from regional import local
import agency_eval as area
from capacity import eligible,quota_summary
import field_budget as device

PROBES=['temp','ph','ec','full']
AGENCIES=['AZ','FL','IN','MN']
US={'B':'regional_test','James':'james_test','VA':'reserve_test','networks':'agency_test'}

def us_files():
    records=[]
    for region,filename in US.items():
        d=table(DATA/(filename+'.csv'))
        d['region']=d.agency if region=='networks' else region
        d['partition']=region
        records.append(d)
    raw=pd.concat(records,ignore_index=True)
    raw[RAIN]=np.nan
    assert not raw.duplicated(KEY).any() and raw.date.min()>='2025-01-01'
    return raw

def reference(r,ref,cols):
    pair=r.merge(ref[KEY+cols],on=KEY,validate='1:1',suffixes=['','_ref'])
    assert len(r)==len(ref)==len(pair)
    for name in cols:
        assert np.allclose(pair[name],pair[name+'_ref'],atol=1e-10,rtol=0),name

def field(raw,ordinary):
    refs=device.all_sites().drop(columns='origin')
    d=device.test(raw,refs,'dry')
    historic=pd.read_csv(OUT/'field_predictions.csv',dtype={'site_id':str})
    historic=historic[historic.cohort.isin(['regional_test','james_test'])&historic.weather.eq('dry')]
    d=d.merge(raw[KEY+['region','partition']],on=KEY,validate='1:1')
    reference(d[d.region.isin(['B','James'])],historic,PROBES+['map','high'])
    assert not d[d.partition.isin(['VA','networks'])].profile.any()
    for band in ['standard','review']:
        x=device.choices(d,'dry',band)
        # The extra control uses the full probe without position at unknown
        # stations. At known stations all options retain the same site context.
        x['auto_control']=x.station.fillna(x.full)
        x['auto_control_cut']=np.where(x.profile,x.station_cut,x.full_cut)
        for group,q in x.groupby('region'):
            original=raw[raw.region.eq(group)]
            for name in PROBES+['control']:
                k='auto_'+name
                ordinary.append(dict(region=group,band=band,probe=name,available=len(original),
                     unscored_high=int(original.high.sum()-q.high.sum()),profiled=int(q.profile.sum()),
                     **counts(q.high,q[k],q[k+'_cut'])))
    # The ranking comparison uses the raw research score. No flag threshold,
    # including a site-specific or profile-specific one, enters this ranking.
    for group,q in x.groupby('region'):
        out=q[KEY+['high']].copy()
        for name in PROBES+['control']:out[name]=q['auto_'+name]
        out['basin']=q.site_id if group=='James' else q.huc8
        yield 'device',group,out

def local_comparisons(raw):
    past=table(DATA/'agency_past.csv')
    virginia=table(DATA/'reserve_past.csv')
    agency=pd.read_csv(OUT/'agency_predictions.csv',dtype={'site_id':str,'basin':str})
    study=pd.read_csv(OUT/'capacity_predictions.csv',dtype={'site_id':str})
    for region in ['VA','LAO',*AGENCIES]:
        if region=='LAO':
            d,year=local.rows('lao')
            train=d[d.date<='2017-12-17'].copy()
            test=d[d.year.ge(year)].copy()
        else:
            year=2025
            train=eligible(virginia if region=='VA' else past[past.agency.eq(region)])
            test=eligible(raw[raw.region.eq(region)])
        assert train.date.max()<test.date.min() and len(set(train.ecoli_unit)|set(test.ecoli_unit))==1
        for design in (['returning'] if region=='VA' else ['returning','other']):
            def compare(a,b):
                if design=='returning':return local.apply(a,b,year)
                return area.without_history(a,b,'site_id' if region=='LAO' else 'huc8',year)
            out=compare(train,test)
            if design=='returning' and region in ['VA','LAO']:
                base=study[study.region.eq('reserve' if region=='VA' else 'lao')]
            else:
                base=agency[agency.agency.eq(region)&agency.policy.eq(design)]
            reference(out,base,['high','rate','season','combo'])
            out=out.rename(columns={'combo':'full'})
            # All inputs have already passed the common range checks. A constant
            # column becomes zero under centering, so it carries no information.
            # This leaves the original solver, weights and regularizer unchanged.
            for probe,omitted in [('temp',[PH,EC]),('ph',[EC]),('ec',[PH])]:
                keep={k:7.0 if k==PH else 127.0 for k in omitted}
                ablated=compare(train.assign(**keep),test.assign(**keep))
                reference(ablated,out,['high','rate','season'])
                out=out.merge(ablated[KEY+['combo']].rename(columns={'combo':probe}),on=KEY,validate='1:1')
            if region=='LAO':out['basin']=out.site_id
            else:out=out.merge(test[KEY+['huc8']].rename(columns={'huc8':'basin'}),on=KEY,validate='1:1')
            assert (out.training_end<out.date).all()
            yield design,region,out

def run():
    device.check()
    raw=us_files()
    ordinary=[];rank=[];uncertainty=[];pred=[];groups={}
    for method,region,q in [*field(raw,ordinary),*local_comparisons(raw)]:
        names=PROBES+(['control'] if method=='device' else ['season','rate'])
        assert np.isfinite(q[names]).all().all()
        pred.append(q.assign(method=method,region=region))
        for name in names:
            rank.append(dict(method=method,region=region,probe=name,**quota_summary(q,name,3)))
        aggregate='networks' if region in AGENCIES else region
        groups.setdefault((method,aggregate),{})[region]=q
    summary=pd.DataFrame(rank)
    for (method,group),sub in groups.items():
        if group=='networks':
            assert set(sub)==set(AGENCIES)
            selected=summary[(summary.method==method)&summary.region.isin(AGENCIES)]
            for name,values in selected.groupby('probe'):
                totals={c:values[c].sum() for c in ['n','events','sites','slots','caught','missed','false']}
                rank.append(dict(method=method,region=group,probe=name,**totals,
                        recall=totals['caught']/totals['events'],precision=totals['caught']/totals['slots']))
        for name in (['full','control'] if method=='device' else ['full']):
            result=area.paired(sub,name,'ph')
            uncertainty.append(dict(method=method,region=group,left=name,right='ph',**result))
    ranked=pd.DataFrame(rank)
    for name,frame in [('rank',ranked),('flags',pd.DataFrame(ordinary)),('paired',pd.DataFrame(uncertainty)),
                       ('predictions',pd.concat(pred,ignore_index=True))]:
        frame.to_csv(OUT/('sensor_'+name+'.csv'),index=False)
    print(ranked.pivot(index=['method','region','n','slots'],columns='probe',values='caught').round(1).to_string())
    print(pd.DataFrame(uncertainty).round(2).to_string(index=False))

if __name__=='__main__':run()
