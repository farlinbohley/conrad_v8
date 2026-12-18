"""Historical diversity experiment. 2012–23 stream monitoring only, no transfer basins."""
from pathlib import Path
import sys
import csv
import json
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
import numpy as np
import pandas as pd
from sklearn.metrics.pairwise import haversine_distances
import collect as c
from prepare import table, DATA, GEO, saved_gauges

c.CACHE=Path(__file__).resolve().parent/'additional'
c.CACHE.mkdir(exist_ok=True)
DATES=dict(startDateLo="01-01-2012",startDateHi="12-31-2023",mimeType="csv",zip="yes")
REGIONS={'NWIS':'01 04 05 09 11 12 13 16 19 22 24 25 28 30 31 34 35 37 40 41 45 46 47 48 49 53 54 56'.split(),
         'STORET':'04 06 08 13 17 18 19 24 26 29 36 37 40 41 42 45 47 48 51 53 55'.split()}


def stations(pair):
    provider,st=pair
    return c.fetch(st+'_'+provider+'_station','Station',dict(statecode='US:'+st,providers=provider,
                   characteristicName=c.CHARS[0],**DATES))


def choose():
    # Exclude by geography BEFORE requesting the historical water measurements.
    exclude=pd.read_csv(DATA/'transfer_measurements.csv',dtype=str,usecols=['huc8','site_id'])
    blocked=set(exclude.huc8)
    omit=set(exclude.site_id)
    already=set(table(DATA/'train.csv').site_id)
    gauges,_=saved_gauges()
    entries=[]
    for provider in REGIONS:
        for st in REGIONS[provider]:
            f=c.CACHE/(st+'_'+provider+'_station.zip')
            if not f.exists(): continue
            for r in c.read(f):
                h,s=r['Location_HUCEightDigitCode'],r['Location_Identifier']
                if r['Location_Type'] not in ['Stream','River/Stream'] or len(h)!=8 or not h.isdigit():continue
                if h in blocked or s in omit:continue
                if s in already and st in ['06','08','17','18','20','21','26','27','29','36','39','42','51','55']:continue
                try: lat,lon=float(r['Location_Latitude']),float(r['Location_Longitude'])
                except ValueError:continue
                if not (-130<=lon<=-60 and 20<=lat<=55):continue
                entries.append(dict(provider=provider,st=st,site_id=s,latitude=lat,longitude=lon,huc8=h))
    d=pd.DataFrame(entries).drop_duplicates('site_id').reset_index(drop=True)
    distances=[]
    for k in range(0,len(d),1000):
        distances.extend(6371*haversine_distances(np.radians(d.iloc[k:k+1000][GEO]),np.radians(gauges[GEO])).min(axis=1))
    d['km']=distances
    d['recur']=d.site_id.isin(already).astype(int)
    d=d.sort_values(['recur','km','site_id'],ascending=[False,True,True])
    d['rank']=d.groupby(['provider','st','huc8']).cumcount()
    d['priority']=np.minimum(d['rank'],5)*4+np.maximum(d.km-25,0)-d.recur*12
    d=d.sort_values(['priority','km','site_id'])
    groups=[]
    for (provider,st),x in d.groupby(['provider','st']):
        x=x.head(48 if provider=='NWIS' else 32)
        groups.append(x)
    chosen=pd.concat(groups).sort_values(['provider','st','site_id'])
    chosen.to_csv(DATA/'additional_stations.csv',index=False)
    print('candidates',len(chosen),'geographies',chosen.huc8.nunique(),'sites with 2024',chosen.recur.sum(),flush=True)
    return chosen


def groups(d):
    for (provider,st),x in d.groupby(['provider','st']):
        for i in range(0,len(x),16):
            yield st+'_'+provider+'_%03d'%i,provider,x.site_id.iloc[i:i+16].tolist()


def get(args):
    key,provider,batch=args
    return c.fetch(key,'Result',dict(siteid=batch,providers=provider,characteristicName=c.CHARS,
                                     dataProfile='basicPhysChem',**DATES))


if __name__=='__main__':
    with ThreadPoolExecutor(max_workers=2) as pool:
        if 'stations' in sys.argv:
            list(pool.map(stations,[(p,s) for p in REGIONS for s in REGIONS[p]]))
        selected=choose()
        if 'results' in sys.argv:
            list(pool.map(get,groups(selected)))
    (DATA/'additional_sources.json').write_text(json.dumps({p.name:dict(sha256=c.sha(p),url=p.with_suffix('.url').read_text().strip()) for p in sorted(c.CACHE.glob('*.zip'))},indent=2)+'\n')
