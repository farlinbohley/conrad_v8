"""Additional test on unobserved US watersheds, with the locked dated history policy."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd
import json
from field_model import ROOT,KEY,GEO,DATA,OUT,table,digest
from field_release import LOCK
from gauges import attach
from us_local import run

def prepare(download):
    cfg=json.loads((OUT/'review.json').read_text())
    assert digest(LOCK)==cfg['standard']
    assert all(digest(ROOT/f)==h for f,h in cfg['sha256'].items())
    d=table(DATA/'regional_future.csv')
    assert d.date.min()>='2025-01-01' and d.date.max()<='2026-12-11'
    dates=attach(d[KEY+GEO],'regional',n=2,download=download)
    d=d.merge(dates,on=KEY+GEO,validate='1:1')
    d.to_csv(DATA/'regional_test.csv',index=False,float_format='%.16g')
    run('regional')

if __name__=='__main__':prepare('fetch' in sys.argv)
