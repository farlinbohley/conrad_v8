"""Offline input audit for a separate matched Hong Kong EPD hardware study."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import csv
import json
import unicodedata
import sys
import subprocess
import time
import re
import pandas as pd
from prepare import DATA,digest

DIR=Path(__file__).resolve().parent/'hk'
DIR.mkdir(exist_ok=True)
BASE='https://cd.epic.epd.gov.hk/riverpsi/en/riverhistorical/river-historical-{}-en.csv'
YEARS=range(2010,2026)
NAMES={'date':'Dates','zone':'Water Control Zone','river':'River','site_id':'Station','sample':'Sample No',
       'temp':'Water Temperature (','ph':'pH','ec':'Conductivity (','ntu':'Turbidity (','count':'E. coli ('}


def get(year):
    p=DIR/f'{year}.csv'
    if not p.is_file():
        dest=p.with_suffix('.part')
        subprocess.run(['curl','--max-time','45','--max-filesize','5000000','-fsSL',BASE.format(year),'-o',str(dest)],check=True)
        assert 'River' in dest.read_text(encoding='utf-8-sig')[:300]
        dest.replace(p)
        time.sleep(.3)
    print(year,p.stat().st_size,flush=True)
    return p


def prepare():
    frames=[];sources=[]
    for year in YEARS:
        p=DIR/f'{year}.csv'
        a=pd.read_csv(p,dtype=str,keep_default_na=False,encoding='utf-8-sig')
        a.columns=[' '.join(unicodedata.normalize('NFKC',c.strip()).split()) for c in a]
        names={v:k for k,n in NAMES.items() for v in a if v.startswith(n)}
        assert len(names)==len(NAMES),(year,a.columns,names)
        a=a[list(names)].rename(columns=names)
        a['year']=year
        assert a.date.str.startswith(str(year)).all()
        frames.append(a)
        sources.append(dict(year=year,sha256=digest(p),url=BASE.format(year),rows=len(a)))
    d=pd.concat(frames,ignore_index=True)
    for c in ['temp','ph','ec','ntu','count']:
        # Exact, uncensored numbers only, with the same subjects across hardware tiers.
        d[c]=pd.to_numeric(d[c],errors='coerce')
    keep=(d.temp.between(0,45)&d.ph.between(2,12)&d.ec.ge(1)&d.ec.lt(2000)&d.ntu.ge(0)&d['count'].ge(0))
    x=d[keep].sort_values(['site_id','date','sample']).drop_duplicates(['site_id','date'])
    assert x.river.str.len().min() and x.site_id.str.len().min()
    x=x.sort_values(['date','site_id']).reset_index(drop=True)
    x.to_csv(DATA/'hk_paired.csv',index=False)
    (DATA/'hk_sources.json').write_text(json.dumps(sources,indent=2)+'\n')
    print('source rows',len(d),'EC outside range',(~(d.ec.ge(1)&d.ec.lt(2000))).sum(),'matched',len(x),
          'stations',x.site_id.nunique(),'rivers',x.river.nunique())
    print(x.groupby('year').size().to_dict())

if __name__=='__main__':
    if 'fetch' in sys.argv:
        with ThreadPoolExecutor(max_workers=2) as pool:list(pool.map(get,YEARS))
    prepare()
