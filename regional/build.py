"""Package a private, repeatable retrospective comparison. No server or Python needed by users."""
import csv,io,json,re
from pathlib import Path
if __package__:
    from . import networks
else:
    import networks
HERE=Path(__file__).resolve().parent
BASE=HERE.parent
KEYS='site_id,date,water_temp_c,ph,specific_conductance_us_cm,ecoli_per_100ml,ecoli_unit'.split(',')

def example():
    data=io.StringIO()
    out=csv.DictWriter(data,KEYS,lineterminator='\n',extrasaction='ignore')
    out.writeheader()
    with (BASE/'data'/'lao.csv').open() as f:
        for row in csv.DictReader(f):
            if row['series']!='campaign':out.writerow(row)
    assert len(data.getvalue().splitlines())==1253
    return data.getvalue()
def instrument():
    # The analysis underlying the independent test stays byte-for-byte frozen.
    # The only new output is a set of aggregates over its existing held-out rows.
    core=(HERE/'audit.js').read_text()
    marker=',stats};'
    assert core.count(marker)==1
    exports='return {run,parseRows,header};'
    assert core.count(exports)==1
    core=core.replace(exports,(HERE/'other.js').read_text()+'\nreturn {run,parseRows,header,otherAreas};')
    return (HERE/'quota.js').read_text()+'\n'+core.replace(marker,',stats,capacity:capacityCheck(q)};')

def render():
    h=(BASE/'hardware/ConradField/Log.h').read_text()
    header=re.search(r'return "(sequence,local_time,[^"]+)";',h).group(1)
    fields=dict(AREAS=networks.examples(KEYS),AREA_UI=(HERE/'other_ui.js').read_text(),EXAMPLE=json.dumps(example()).replace('<',r'\u003c'),HEADER=json.dumps(header),
                AUDIT=instrument(),USFILE=json.dumps((HERE/'example_virginia.csv').read_text()).replace('<',r'\u003c'),UI=(HERE/'page.js').read_text(),CSS=(BASE/'prototype/style.css').read_text())
    return re.sub('@@([A-Z_]+)@@',lambda m:fields[m[1]],(HERE/'page.html').read_text())
if __name__=='__main__':
    (HERE/'example_laos.csv').write_text(example())
    (HERE/'template.csv').write_text(','.join(KEYS)+'\n')
    target=BASE/'Regional.html'
    target.write_text(render())
    print(target.name,target.stat().st_size)
