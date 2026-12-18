"""Compare review vs standard, and whether scores rank different visits at a given station."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import json
import pandas as pd
import numpy as np
from sklearn.metrics import roc_auc_score
from field_model import OUT,ROOT,KEY,DATA,table,digest,counts
from field_release import LOCK,check
from evaluate import bootstrap,stats


def run(regional):
    check()
    rule=json.loads((OUT/'review.json').read_text())
    assert digest(LOCK)==rule['standard']
    assert all(digest(ROOT/f)==h for f,h in rule['sha256'].items())
    review=rule['review']
    checks=[];summary=[];by_site=[]
    for name in ['archive','transfer','pilot_updated']+(['regional_updated'] if regional else []):
        z=pd.read_csv(OUT/(name+'_predictions.csv'),dtype={'huc8':str,'state_fips':str})
        z=z.dropna(subset=['route_wet']).copy()
        z=z[z.route_dry.notna()]
        for suffix in ['dry','wet']:
            z['standard']=z['route_'+suffix]
            z['standard_cut']=z['route_'+suffix+'_cut']
            z['review']=z['standard']
            z['review_cut']=np.where(z.known,review['station_'+suffix],review['map_'+suffix])
            assert z.review_cut.le(z.standard_cut).all()
            groups=[('matched',z),('profiled',z[z.known]),('no_profile',z[~z.known]),('device',z[z.in_range])]
            groups.extend(('state_'+s,g) for s,g in z.groupby('state_fips'))
            for scope,g in groups:
                if g.empty:continue
                for k in ['standard','review']:
                    summary.append(dict(cohort=name,scope=scope,weather=suffix,band=k,sites=g.site_id.nunique(),
                                basins=g.huc8.nunique(),known=g.known.sum(),**stats(g,k)))
                if scope in ['matched','profiled','device']:
                    checks.extend(dict(cohort=name,scope=scope,weather=suffix,**x) for x in bootstrap(g,'review','standard'))
            known=z[z.known]
            by_site.extend(within(name,suffix,known,['standard']))
    h=pd.read_csv(OUT/'history_transfer_predictions.csv')
    for (tag,policy),g in h.groupby(['region','policy']):
        by_site.extend(within(tag,policy,g,['earlier_rate','past_only','local_departures','all_meter']))
    for f,rows in [('review_results',summary),('review_intervals',checks),('within_site',by_site)]:
        pd.DataFrame(rows).to_csv(OUT/(f+'.csv'),index=False)
    report=pd.DataFrame(summary)
    print(report[report.scope.eq('matched')][['cohort','weather','band','n','known','tp','fp','fn','tn','accuracy','recall','precision']].round(3).to_string(index=False))
    print(pd.DataFrame(by_site).round(3).to_string(index=False))


def within(region,setting,z,methods):
    rows=[]
    # Use only stations with at least 3 elevated and 3 non-elevated visits.
    for k in methods:
        scores=[];pairs=[];n=0
        for s,g in z.groupby('site_id'):
            hits=g.high.sum()
            if min(hits,len(g)-hits)<3: continue
            scores.append(roc_auc_score(g.high,g[k]))
            pairs.append(hits*(len(g)-hits))
            n+=len(g)
        if not scores:continue
        scores=np.asarray(scores)
        # Mean site AUROC gives an equal vote to each qualifying station.
        b=np.random.default_rng(417).choice(scores,(5000,len(scores))).mean(axis=1)
        rows.append(dict(region=region,setting=setting,method=k,sites=len(scores),n=n,
              mean_auc=scores.mean(),lo=np.quantile(b,.025),hi=np.quantile(b,.975),pair_auc=np.average(scores,weights=pairs)))
    return rows


if __name__=='__main__':run('regional' in sys.argv)
