"""Display held-out station results. No threshold selection here."""
from adaptation import *
from evaluate import bootstrap
from field_check import grouped_ci

def apply(region):
    verify();check()
    cfg=json.loads(FROZEN.read_text())
    for f,h in cfg['inputs'].items():assert digest(ROOT/f)==h
    prior=table(DATA/(region+'_past.csv'))
    raw=table(DATA/(region+'_test.csv'))
    assert raw.date.min()>='2025-01-01' and prior.date.max()<='2024-12-17' and set(raw.activity).isdisjoint(prior.activity)
    d=frames(prior,raw,2025)
    if region=='virginia':
        for name in ['train','archive','additional','transfer','regional_test','james_test','regional_pilot','regional_history','james_past']:
            assert not set(d.site_id)&set(table(DATA/(name+'.csv')).site_id)
    thresholds=cfg['thresholds']
    methods=['standard','review','james']+(['virginia'] if region=='virginia' else [])
    for m in EXPERIMENTS:
        for source,spec in thresholds.items():
            if source=='virginia' and region=='james':continue
            d[m+'_'+source]=np.where(d.known,spec['station']['cutoff'][m],spec['no_profile']['cutoff'][m])
    summary=[];paired=[];intervals=[]
    for scope,w in [('all',None),('known',True),('unknown',False)]+[(h,h) for h in sorted(d.huc8.unique())]:
        sub=d if w is None else (d[d.known==w] if isinstance(w,bool) else d[d.huc8==w])
        if sub.empty:continue
        for m in EXPERIMENTS:
            match=sub[['site_id','date','high','huc8']].copy()
            for b in methods:
                if m+'_'+b not in sub:continue
                match[b]=sub[m]
                match[b+'_cut']=sub[m+'_'+b]
                gap=match[b]-match[b+'_cut']
                c=counts(match.high,gap,0.)
                details=dict(cohort=region,scope=scope,probe=m,rule=b)
                # Confusion uses cutoffs that vary by station coverage. Report raw-score AUROC separately.
                c['margin_auc']=c.pop('auc')
                c['raw_auc']=counts(match.high,match[b],.5)['auc']
                summary.append(dict(**details,sites=sub.site_id.nunique(),profiled=int(sub.known.sum()),**c))
                if m=='full' and scope=='all':
                    intervals.extend(grouped_ci(dict(**details,cluster='site'),sub.assign(huc8=sub.site_id,pred=gap.ge(0))))
            if scope in ['all','known','unknown'] and m in PROBES:
                for name in methods[2:]:
                    for item in bootstrap(match.assign(huc8=match.site_id),name,'review'):
                        item['stations']=item.pop('basins')
                        paired.append(dict(cohort=region,scope=scope,probe=m,**item))
    coverage=dict(cohort=region,sites=raw.site_id.nunique(),total=len(raw),scored=len(d),elevated=raw.high.sum(),
        elevated_unscored=raw.high.sum()-d.high.sum(),same_activity=raw.match.eq('activity').sum(),
        min_date=raw.date.min(),max_date=raw.date.max(),min_huc=d.huc8.nunique(),unit='|'.join(sorted(raw.ecoli_unit.unique())))
    print(coverage)
    return pd.DataFrame(summary),d.assign(cohort=region),pd.DataFrame(paired),pd.DataFrame([coverage]),pd.DataFrame(intervals)

def run(tags):
    items=[apply(t) for t in tags]
    for name,frames in zip(['summary','predictions','paired','coverage','intervals'],zip(*items)):
        df=pd.concat(frames)
        if name=='summary':
            print(df.query("probe=='full' and scope in ['all','02080204']")[['cohort','scope','rule','n','tp','fp','fn','tn','accuracy','recall','precision','raw_auc']].round(3).to_string(index=False))
        df.to_csv(OUT/('adapt_'+name+'.csv'),index=False)

if __name__=='__main__':run(['james','virginia'] if 'james' not in sys.argv else ['james'])
