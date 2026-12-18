"""Extend prior-date rainfall coverage from NOAA, chosen on coordinates only."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys
import time
import pandas as pd
import numpy as np
from sklearn.metrics.pairwise import haversine_distances
from prepare import INVENTORY, GEO, CACHE, DATA, OLD, digest, meteo, saved_gauges, table, KEY, RAIN

BASE='https://www.ncei.noaa.gov/pub/data/ghcn/daily/all/'
CACHE.mkdir(parents=True,exist_ok=True)


def fetch(s):
    assert s.startswith(('USW','USC')) and s.isalnum() and len(s)==11
    dest=CACHE/(s+'.dly')
    if dest.exists(): return
    tmp=dest.with_suffix('.part')
    rc=subprocess.run(['curl','-fsSL','--compressed','--max-time','65','--max-filesize','12000000',
                BASE+dest.name,'-o',str(tmp)]).returncode
    if not rc and tmp.open('rb').read(11)==s.encode():
        tmp.replace(dest)
    else: print('Unavailable',s,flush=True)
    time.sleep(.35)


def inventory():
    with INVENTORY.open() as f:
        sites=[l.split() for l in f if l.startswith(('USW','USC')) and ' PRCP ' in l and
                int(l.split()[-2])<=2023 and int(l.split()[-1])>=2026]
    return pd.DataFrame(sites,columns=['id',*GEO,'element','first','last']).sort_values('id').reset_index(drop=True)


def attach(d,group,n=2,download=True):
    stations=d.groupby('site_id')[GEO].first()
    inv=inventory()
    km=6371*haversine_distances(np.radians(stations),np.radians(inv[GEO].astype(float)))
    rows=np.arange(len(stations))[:,None]
    near=np.argsort(km,kind='stable')[:,:n]
    wanted=sorted(inv.id.to_numpy()[np.unique(near[km[rows,near]<=50])])
    loc,src=saved_gauges()
    # Freeze a separate gauge pool for each extract.
    needed=[s for s in wanted if s not in src and not (CACHE/(s+'.dly')).is_file()]
    print(group, 'sites',len(stations),'wanted',len(wanted),'needed',len(needed),flush=True)
    if download and needed:
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(fetch,needed))
    src.update({p.stem:p for p in CACHE.glob('*.dly')})
    g=inv[inv.id.isin(wanted) & inv.id.isin(src)].reset_index(drop=True)
    if g.empty: raise RuntimeError("No gauges")
    g['sha256']=[digest(src[s]) for s in g.id]
    g['url']=BASE+g.id+'.dly'
    g.to_csv(DATA/(group+'_gauges.csv'),index=False)
    out=meteo(d,g,src,DATA/(group+'_prcp.dly.gz'))
    print(group, out[RAIN].notna().sum().to_dict(), 'median distance',out.gauge_km.median())
    return out


def extend():
    t=table(DATA/'historical.csv')
    sel=t.source_group.eq('v7_history')
    d=t[sel].copy()
    x=attach(d,'history',n=2)
    cols=RAIN+['gauge_id','gauge_km']
    use=x.rain_7d_mm.notna() & (d.gauge_km.isna() | x.gauge_km.lt(d.gauge_km))
    t.loc[x[use].index,cols]=x.loc[use,cols]
    assert t.date.max()<='2024-12-17'
    print('Update',use.sum(),'full weeks',t.loc[sel,'rain_7d_mm'].notna().sum())
    t.to_csv(DATA/'train.csv',index=False,float_format='%.16g')


if __name__=='__main__':
    if 'history' in sys.argv: extend()
    if 'transfer' in sys.argv:
        t=table(DATA/'transfer_measurements.csv')
        out=attach(t[KEY+GEO],'transfer',n=2)
        t.merge(out,on=KEY+GEO,validate='1:1').to_csv(DATA/'transfer.csv',index=False,float_format='%.16g')
