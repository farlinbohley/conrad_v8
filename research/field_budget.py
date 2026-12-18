"""Compare sensor inputs with the same quality filters and device resolution at each station."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
from field_model import ROOT,DATA,OUT,KEY,GEO,RAIN,METER,T,PH,EC,table,counts,readable,matrix,digest
from field_extension import all_sites,cutoff,score,check,bands,config
from field_check import quantize,grouped_ci
from hardware_effect import in_range
from compact import get_config,predict_compact
from season import join,make
from evaluate import bootstrap
TAGS=['archive','transfer','regional_test','james_test']
PROBES=['temp','ph','ec','full']

def test(raw,refs,weather):
    z=raw[in_range(raw)].copy()
    if weather=='wet':z=z[readable(z)]
    d=quantize(z)
    d=d[in_range(d)].reset_index(drop=True)
    d['_idx']=d.index
    s=join(d,refs).set_index('_idx')
    xs=make(s);x=matrix(d)
    out=d[KEY+['state_fips','huc8','high']].copy()
    out['match']=d['match'] if 'match' in d else 'archive'
    out['profile']=out.index.isin(s.index)
    out['status']='test'
    out['prior']=s.rate
    for name in ['temp','ph','ec','full','map','station','s_temp','s_ph','s_ec','s_baseline','s_combo']:
        mode=name+'_'+weather
        use=xs if name.startswith('s') else x
        sc=score(mode,use) if name not in ['s_baseline','s_combo'] else predict_compact(mode,use)
        out.loc[use.index,name]=sc
    return out

def cut(name,wet,b):
    if name=='prior':return .5
    spec=config()['models'][name+'_'+wet]
    return spec['cutoff'] if b=='standard' else bands()[name+'_'+wet]

def choices(q,w,b):
    z=q.copy()
    for name in ['temp','ph','ec','full','map','station','s_temp','s_ph','s_ec','s_baseline','s_combo','prior']:
        z[name+'_cut']=cut(name,w,b)
    for k in PROBES:
        local='s_'+k if k!='full' else 'station'
        fallback=k if k!='full' else 'map'
        r='auto_'+k
        z[r]=z[local].fillna(z[fallback])
        z[r+'_cut']=np.where(z.profile,z[local+'_cut'],z[fallback+'_cut'])
    return z

def run():
    check()
    plan=json.loads((OUT/'james_plan.json').read_text())
    assert all(digest(ROOT/f)==sha for f,sha in plan['sha256'].items())
    refs=all_sites().drop(columns='origin')
    summary=[];details=[];pairs=[];intervals=[];coverage=[]
    for tag in TAGS:
        raw=table(DATA/(tag+'.csv'))
        if tag=='james_test':
            for f in TAGS[:3]+['train','additional']:
                assert set(raw.site_id).isdisjoint(table(DATA/(f+'.csv')).site_id)
        for weather in ['dry','wet']:
            v=test(raw,refs,weather)
            details.append(v.assign(cohort=tag,weather=weather))
            for scope,a in [('overall',raw)]+([('rivanna',raw[raw.huc8.eq('02080204')])] if tag=='james_test' else []):
                at=v[v.site_id.isin(a.site_id)].copy()
                coverage.append(dict(cohort=tag,weather=weather,scope=scope,rows=len(a),sites=a.site_id.nunique(),
                 basins=a.huc8.nunique(),positives=a.high.sum(),range_only=in_range(a).sum(),meter_high=a[EC].ge(2000).sum(),
                 same_activity=(a.match.eq('activity').sum() if 'match' in a else None),
                 scored=len(at),scored_sites=at.site_id.nunique(),known=at.profile.sum(),known_sites=at[at.profile].site_id.nunique(),
                 missed_coverage=a.high.sum()-at.high.sum()))
            for b in ['standard','review']:
                z=choices(v,weather,b)
                scopes=[('all',z),('known',z[z.profile]),('unknown',z[~z.profile])]
                if tag=='james_test':
                    u=z[z.huc8.eq('02080204')]
                    scopes.extend([('rivanna',u),('rivanna_known',u[u.profile])])
                    scopes.extend([('huc_'+h,g) for h,g in z.groupby('huc8')])
                for scope,rows in scopes:
                    if rows.empty:continue
                    group=dict(cohort=tag,scope=scope,weather=weather,band=b)
                    models=['auto_'+m for m in PROBES]+PROBES+['map']
                    if rows.profile.all():models+=['s_baseline','s_combo','prior']
                    for m in models:
                        vals=rows[m]-rows[m+'_cut']
                        stats=counts(rows.high,vals,0)
                        summary.append(dict(**group,model=m,sites=rows.site_id.nunique(),profiled=int(rows.profile.sum()),**stats))
                        if tag=='james_test' and m=='auto_full' and scope in ['all','known','rivanna','unknown']:
                            # Cluster the James River observations by station for this descriptive interval.
                            ci=grouped_ci(dict(**group,model=m,cluster='station'),rows.assign(huc8=rows.site_id,pred=vals.ge(0)))
                            intervals.extend(ci)
                    if scope in ['all','known','rivanna','rivanna_known']:
                        lefts=[('auto_full','auto_'+p) for p in ['temp','ph','ec']]+[('auto_full','map')]
                        if scope.endswith('known'):lefts+=[('auto_full','prior'),('auto_full','s_baseline'),('s_combo','auto_ph'),('s_combo','auto_ec')]
                        for left,right in lefts:
                            if rows.site_id.nunique()<2:continue
                            group_by='site_id' if tag=='james_test' else 'huc8'
                            for m in bootstrap(rows.assign(huc8=rows[group_by]),left,right):
                                m['clusters']=m.pop('basins')
                                pairs.append(dict(**group,cluster=group_by,**m))
    for k,df in [('budget',pd.DataFrame(summary)),('coverage',pd.DataFrame(coverage)),('sensitivity',pd.DataFrame(intervals)),('comparisons',pd.DataFrame(pairs)),('predictions',pd.concat(details))]:
        df.to_csv(OUT/('field_'+k+'.csv'),index=False)
    print(pd.DataFrame(coverage).query("cohort=='james_test'").to_string(index=False))
    print(pd.DataFrame(summary).query("cohort=='james_test' and weather=='dry' and scope in ('rivanna','all','known') and model in ('auto_full','auto_ph','auto_ec','prior')")[['scope','band','model','n','tp','fp','fn','tn','accuracy','recall','precision']].round(3).to_string(index=False))
if __name__=='__main__':run()
