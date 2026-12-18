"""Package a one-device silent-pilot workflow with a clearly identified historical simulation."""
from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP
import csv, io, re, json
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
LEDGER=re.search(r"const header='([^']+)';",(HERE/'merge.js').read_text())[1]
HEADER=re.search(r'return "(sequence,local_time,[^"]+)";',(ROOT/'hardware/ConradField/Log.h').read_text())[1]

def read(name):
    with (ROOT/'data'/name).open(encoding='utf8',newline='') as f:
        return list(csv.DictReader(f))

def table(rows,header):
    f=io.StringIO()
    out=csv.writer(f,lineterminator='\n')
    out.writerow(header.split(','))
    out.writerows(rows)
    return f.getvalue()

def rounded(s,precision):
    return str(Decimal(s).quantize(Decimal(precision),rounding=ROUND_HALF_UP))

def example(tag):
    # These are public station-days, not measured on a Conrad device. Only the file layout is simulated.
    visits=[r for r in read('james_test.csv') if r['huc8']=='02080204']
    visits.sort(key=lambda r:(r['date'],r['time'],r['site_id']))
    ids=sorted({r['site_id'] for r in visits})
    selected={r['site_id'] for r in read('firmware_sites.csv')}
    assert len(visits)==118 and len(ids)==11 and len(set(ids)&selected)==10
    ledger=[];exports=[]
    for k,r in enumerate(visits,1):
        site=r['site_id'];token=f'L{ids.index(site)+1:06}'
        location=[site,'',''] if site in selected else ['',rounded(r['latitude'],'.00001'),rounded(r['longitude'],'.00001')]
        ledger.append([token,r['date'],r['time'],*location,r['ecoli_per_100ml'],r['ecoli_unit'],'',''])
        water=[rounded(r[name],q) for name,q in [('water_temp_c','.1'),('ph','.01'),('specific_conductance_us_cm','.1')]]
        exports.append([k,r['date']+' '+r['time'],'Combo K=1','Readings only',token,'','',*water,*['']*8,'Readings only','',tag])
    assert all(len(r)==21 for r in exports)
    windows=[table(exports[max(0,i-32):i],HEADER) for i in (30,60,90,118)]
    return dict(schedule=table(ledger,LEDGER),backups=windows)

def render():
    model=(ROOT/'prototype/packed.json').read_text().strip()
    mock=example(json.loads(model)['id'])
    fields=dict(CSS=(ROOT/'prototype/style.css').read_text(),ENGINE=(ROOT/'prototype/engine.js').read_text(),
        CORE=(HERE/'merge.js').read_text(),PAGE=(HERE/'page.js').read_text(),MODEL=model,
        HEADER=json.dumps(HEADER),MOCK=json.dumps(mock,separators=(',',':')).replace('<',r'\u003c'))
    assert '<' not in model
    return re.sub('@@([A-Z]+)@@',lambda m:fields[m[1]],(HERE/'page.html').read_text())
if __name__=='__main__':
    target=ROOT/'Pilot.html'
    target.write_text(render(),encoding='utf8')
    print(target.name,target.stat().st_size)
