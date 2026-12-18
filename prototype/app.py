"""Regenerate the self-contained companion from portable weights and the published audit tables."""
from pathlib import Path
import csv,html,json,re,base64
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
DATA=ROOT/'data'
OUT=ROOT/'results'
TARGET=ROOT.parent/'Conrad V8.html'
STATES=dict(zip('01 02 04 05 06 08 09 10 11 12 13 15 16 17 18 19 20 21 22 23 24 25 26 27 28 29 30 31 32 33 34 35 36 37 38 39 40 41 42 44 45 46 47 48 49 50 51 53 54 55 56 72'.split(),
                'AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY PR'.split()))

def read(f):
    with f.open(encoding='utf8',newline='') as fp:return list(csv.DictReader(fp))
def num(s):
    if not s:return None
    v=float(s)
    return int(v) if v.is_integer() else v

def encode(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('<',r'\u003c')

def replay():
    ikey=lambda r:(r['site_id'],r['date'])
    out=[]
    for k,source in enumerate(['archive','transfer','regional_test','james_test']):
        v7={} if k>=2 else {ikey(r):float(r['v7']) for r in read(DATA/('v7_'+source+'.csv'))}
        for r in read(DATA/(source+'.csv')):
            value=lambda key:num(r[key])
            rain=[value(f'rain_{n}d_mm') for n in [1,2,3,7]]
            out.append([r['site_id'],r['date'],r['time'],r['zone'],STATES[r['state_fips'].zfill(2)],k,
                        value('water_temp_c'),value('ph'),value('specific_conductance_us_cm'),
                        rain if None not in rain else None,value('latitude'),value('longitude'),
                        value('ecoli_per_100ml'),r['ecoli_unit'].split('/')[0].upper(),v7.get(ikey(r)),
                        r['huc8'],r.get('match','archive'),r['gauge_id'],value('gauge_km')])
    examples=(ROOT/'hardware'/'ConradField'/'Replay.h').read_text()
    pairs=re.findall(r'^\{\{(\d+),(\d+),(\d+),.*?\}\},"(\d+)"',examples,re.M)
    priority={('USGS-'+c,f'{int(y):04}-{int(m):02}-{int(d):02}'):k for k,(y,m,d,c) in enumerate(pairs)}
    assert len(priority)==10
    out.sort(key=lambda r:(priority.get(tuple(r[:2]),11),r[5],r[1],r[0]))
    assert len(out)==4603 and all(tuple(r[:2]) in priority for r in out[:10])
    return out

def metrics():
    models={'temp','ph','ec','full','map','auto_temp','auto_ph','auto_ec','auto_full','s_baseline'}
    sensors=[r for r in read(OUT/'field_budget.csv') if r['scope'] in {'all','known','unknown','rivanna'} and r['model'] in models]
    offline=[r for r in read(OUT/'offline_metrics.csv') if r['method']=='route' and r['precision_source']=='register']
    intervals=[r for r in read(OUT/'offline_intervals.csv') if r['precision_source']=='register' and r['metric']=='recall']
    coverage=read(OUT/'field_coverage.csv')
    for r in sensors:
        if r['cohort']!='james_test' or r['weather']!='dry' or r['model']!='auto_full':continue
        cov=next(v for v in coverage if v['cohort']=='james_test' and v['weather']=='dry' and v['scope']==('rivanna' if r['scope']=='rivanna' else 'overall'))
        t=dict(r)
        t['band']='std' if r['band']=='standard' else 'review'
        if r['scope'] in ['known','unknown']:
            keys=[v for v in read(OUT/'adapt_predictions.csv') if v['cohort']=='james' and v['known']==str(r['scope']=='known')]
            assert len(keys)==int(r['n'])
            codes={v['site_id'] for v in read(DATA/'firmware_sites.csv')}
            pool=[v for v in read(DATA/'james_test.csv') if (v['site_id'] in codes)==(r['scope']=='known')]
            t['available']=len(pool)
            t['unscored_positive']=sum(float(v['ecoli_per_100ml'])>235 for v in pool)-int(r['positives'])
            t['basins']=len({v['huc8'] for v in keys})
        else:t.update(available=cov['rows'],unscored_positive=cov['missed_coverage'],basins=cov['basins'])
        t['profiled_rows']=r['profiled']
        offline.append(t)
    for r in read(OUT/'field_sensitivity.csv'):
        if r['weather']=='dry' and r['metric']=='recall':
            r['band']='std' if r['band']=='standard' else 'review'
            intervals.append(r)
    return dict(sensors=sensors,offline=offline,intervals=intervals)

def render():
    model=(HERE/'packed.json').read_text().strip()
    assert '<' not in model
    site_count=len(json.loads(model)['sites'])
    fields=dict(ENGINE=(HERE/'engine.js').read_text(),STYLE=(HERE/'style.css').read_text(),LOGIC=(HERE/'ui.js').read_text(),
            CASES=encode(replay()),RESULTS=encode(metrics()),MODEL=model,COUNT=str(site_count),
            SCREEN=base64.b64encode((ROOT/'docs'/'replay.png').read_bytes()).decode())
    return re.sub('@@([A-Z]+)@@',lambda m:fields[m[1]],(HERE/'app.html').read_text())
if __name__=='__main__':
    TARGET.write_text(render())
    print(TARGET.name,TARGET.stat().st_size)
