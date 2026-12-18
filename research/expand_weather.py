"""Choose historical gauges without outcomes. Reuse the saved NOAA data first."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import numpy as np
import pandas as pd
from sklearn.metrics.pairwise import haversine_distances
from gauges import INVENTORY, DATA, CACHE, KEY, GEO, BASE, RAIN, fetch, saved_gauges, digest, table, meteo
from prepare import FIELDS


def choose(d,download=False):
    with INVENTORY.open() as f:
        rows=[l.split() for l in f if l.startswith(('USW','USC')) and ' PRCP ' in l and
              int(l.split()[-2])<=2011 and int(l.split()[-1])>=2023]
    inventory=pd.DataFrame(rows,columns=['id',*GEO,'element','first','last']).sort_values('id').reset_index(drop=True)
    _,local=saved_gauges()
    local.update({p.stem:p for p in CACHE.glob('*.dly')})
    have=inventory.id.isin(local).to_numpy()
    sites=d.groupby('site_id')[GEO].first()
    counts=d.groupby('site_id').size().reindex(sites.index).to_numpy()
    dist=6371*haversine_distances(np.radians(sites),np.radians(inventory[GEO].astype(float)))
    best=np.where(have,dist,np.inf).min(axis=1)
    baseline=((best<=50)*counts).sum()
    # Prioritize stations with many unserved days. Remaining downloads reduce distance.
    keys=np.where((dist<50) & (dist+2.<best[:,None]))
    ids=np.unique(keys[1]); sub=dist[:,ids]
    wanted=[]
    def loss(v):
        return np.minimum(v,50)+100*(v>50)
    for j in range(min(135,len(ids))):
        improvement=loss(best)[:,None]-loss(np.minimum(sub,best[:,None]))
        score=(counts[:,None]**.7 * improvement).sum(axis=0)
        pos=score.argmax()
        if score[pos]<15: break
        best=np.minimum(best,sub[:,pos])
        wanted.append(inventory.id.iat[ids[pos]])
    print('candidate rows',len(d),'before',baseline,'after',((best<=50)*counts).sum(),'downloads',len(wanted),flush=True)
    if download and wanted:
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(fetch,wanted))
        local.update({p.stem:p for p in CACHE.glob('*.dly')})
    g=inventory[inventory.id.isin(local)].reset_index(drop=True)
    km=6371*haversine_distances(np.radians(sites),np.radians(g[GEO].astype(float)))
    take=np.argsort(km,kind='stable')[:,:10]
    g=g.iloc[np.unique(take[np.take_along_axis(km,take,axis=1)<=50])].reset_index(drop=True)
    if g.empty: raise ValueError('Empty weather pool')
    return g,local

def run():
    d=table(DATA/'additional_measurements.csv')
    ref=table(DATA/'train.csv')
    orig=ref.groupby('site_id').huc8.first()
    mismatched=d.site_id.isin(orig.index)&d.site_id.map(orig).ne(d.huc8)
    print('inconsistent watershed',mismatched.sum(),flush=True)
    d=d[~mismatched].copy()
    g,src=choose(d,download='download' in sys.argv)
    if 'preview' in sys.argv:return
    out=meteo(d,g,src,DATA/'additional_prcp.dly.gz')
    g['sha256']=[digest(src[s]) for s in g.id]
    g['url']=BASE+g.id+'.dly'
    g.to_csv(DATA/'additional_gauges.csv',index=False)
    assert len(out)==len(d)
    full=pd.concat([ref[FIELDS],out[FIELDS]],ignore_index=True)
    assert full.groupby('site_id').huc8.nunique().max()==1 and full.date.max()<='2024-12-17'
    assert not full.duplicated(KEY).any()
    assert set(full.huc8).isdisjoint(pd.read_csv(DATA/'transfer_measurements.csv',usecols=['huc8'],dtype=str).huc8)
    # Save extra only, preserving the exact bytes used by the original training run.
    out[FIELDS].to_csv(DATA/'additional.csv',index=False,float_format='%.16g')
    print(out.groupby('source_group').agg(rows=('site_id','size'),with_rain=(RAIN[-1],'count'),median_km=('gauge_km','median')))
    print('total',len(full),'sites',full.site_id.nunique(),'basins',full.huc8.nunique(),'full weeks',full[RAIN[-1]].notna().sum())

if __name__=='__main__':run()
