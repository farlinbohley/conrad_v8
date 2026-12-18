"""Make in-range example records. Keep the number and event count of range exclusions separately."""
from collections import defaultdict
import csv,io,json
from decimal import Decimal,ROUND_HALF_UP
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
def table(file):
    with (ROOT/'data'/file).open(encoding='utf8',newline='') as f:
        yield from csv.DictReader(f)
def examples(keys):
    groups=defaultdict(list)
    excludes=defaultdict(lambda:[0,0])
    order=keys+['area']
    def ok(v):
        t,p,e=v
        return 0<=t<=45 and 2<=p<=12 and 1<=e<2000
    for period in ['past','test']:
        for r in table('agency_'+period+'.csv'):
            name=r['agency'];raw=[Decimal(r[k]) for k in keys[2:5]]
            values=[v.quantize(Decimal(step),rounding=ROUND_HALF_UP) for v,step in zip(raw,['.1','.01','.1'])]
            if not ok(raw) or not ok(values):
                if period=='test':
                    excludes[name][0]+=1;excludes[name][1]+=float(r[keys[5]])>235
                continue
            r.update(dict(zip(keys[2:5],values)))
            r['area']='B'+r['huc8']
            groups[name].append(r)
    for r in table('lao.csv'):
        if r['series']!='campaign':
            r['area']=r['site_id']
            groups['LAO'].append(r)
    output={}
    for name,rows in groups.items():
        f=io.StringIO()
        writer=csv.DictWriter(f,order,lineterminator='\n',extrasaction='ignore')
        writer.writeheader();writer.writerows(rows)
        outside,high=excludes[name]
        output[name]=dict(text=f.getvalue(),year=2018 if name=='LAO' else 2025,outside=outside,high=high)
    assert set(output)=={'AZ','FL','IN','MN','LAO'}
    return json.dumps(output,sort_keys=True,separators=(',',':')).replace('<',r'\u003c')
