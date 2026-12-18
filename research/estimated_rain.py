"""Optional, separate sensitivity test. NASA POWER daily grid estimates, not field gauges."""
from pathlib import Path
import json
from urllib.parse import urlencode
import subprocess
import time
import sys
import numpy as np
import pandas as pd
from prepare import DATA,KEY,RAIN,digest

FOLDER=Path(__file__).resolve().parent/'power'
FOLDER.mkdir(exist_ok=True)
BASE='https://power.larc.nasa.gov/api/temporal/daily/point?'

def attach(d,point):
    lat,lon=point.latitude,point.longitude
    url=BASE+urlencode(dict(parameters='PRECTOTCORR',community='AG',longitude=round(lon,5),latitude=round(lat,5),
           start='20110101',end='20210531',format='JSON',**{'time-standard':'LST'}))
    f=FOLDER/(point.site_id+'.json')
    if not f.exists() and 'fetch' in sys.argv:
        tmp=f.with_suffix('.part')
        rc=subprocess.run(['curl','-fsSL','--max-time','45','--max-filesize','800000',url,'-o',tmp]).returncode
        if not rc and tmp.read_bytes().startswith(b'{'):tmp.replace(f)
        time.sleep(.85)
    if not f.exists():return None
    doc=json.loads(f.read_text())
    unit=doc['parameters']['PRECTOTCORR']['units']
    assert unit.lower() in ('mm/day','mm/d','mm'),unit
    p=pd.Series(doc['properties']['parameter']['PRECTOTCORR'],dtype=float)
    p.index=pd.to_datetime(p.index,format='%Y%m%d')
    p=p.sort_index().asfreq('D')
    p=p.where((p>=0)&(p!=doc['header']['fill_value']))
    day=pd.to_datetime(d.date)
    for n,k in zip([1,2,3,7],RAIN):d[k]=day.map(p.shift(1).rolling(n).sum()).round(3)
    print(point.site_id,len(d),d[RAIN[-1]].notna().sum(),unit,flush=True)
    return d,dict(url=url,sha256=digest(f),units=unit,time=doc['header'].get('time_standard'))


def run():
    a=pd.read_csv(DATA/'lao.csv')
    t=a[~a.series.eq('campaign')]
    sources={};frames=[]
    for site,rows in t.groupby('site_id'):
        assert len(rows[['latitude','longitude']].drop_duplicates())==1
        out=attach(rows[KEY].copy(),rows.iloc[0])
        if out is None:print('Missing',site,flush=True);continue
        df,meta=out
        sources[site]=meta;frames.append(df)
    if frames:
        pd.concat(frames).sort_values(KEY).to_csv(DATA/'lao_estimates.csv',index=False)
        (DATA/'lao_estimates.json').write_text(json.dumps(sources,indent=2)+'\n')

if __name__=='__main__':run()
