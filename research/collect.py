"""Fetch only public stream monitoring data. A separate archive, never training input."""
import csv
import hashlib
import io
import json
import subprocess
import sys
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT.parent / 'conrad_v7'
CACHE = ROOT/'research'/'raw'
CACHE.mkdir(parents=True, exist_ok=True)
# Broad climate and agency coverage. No selection by outcome, model score or regional performance.
STATES = "06 48 04 41 53 08 20 40 19 17 26 39 55 29 18 42 51 37 13 47 01 45 36 24".split()
CHARS = ["Escherichia coli", "Temperature, water", "Specific conductance", "pH"]
DATES = dict(startDateLo="01-01-2025", startDateHi="12-11-2026", mimeType="csv", zip="yes")
URL = "https://www.waterqualitydata.us/wqx3/"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fetch(key, kind, args):
    dest = CACHE / (key + '.zip')
    url = URL + kind + "/search?" + urlencode(args, doseq=True)
    link = dest.with_suffix('.url')
    if dest.exists():
        assert link.read_text().strip() == url
        return dest
    tmp = dest.with_suffix('.part')
    link.write_text(url + '\n')
    rc = subprocess.run(['curl', '--max-time', '75', '--connect-timeout', '12',
                         '--max-filesize', '25000000','-fsSL', url, '-o', tmp]).returncode
    time.sleep(0.4)
    if rc or not zipfile.is_zipfile(tmp):
        print(key, "unavailable", rc, flush=True)
        return None
    tmp.replace(dest)
    print(key, dest.stat().st_size, flush=True)
    return dest


def read(f):
    with zipfile.ZipFile(f) as z:
        with z.open(next(n for n in z.namelist() if n.lower().endswith('.csv'))) as data:
            yield from csv.DictReader(io.TextIOWrapper(data, encoding='utf-8-sig'))


def old_ids():
    files = [OLD/'data'/f'{n}.csv' for n in ('streams','excluded','geographic')] + [OLD/'blind'/'independent.csv']
    old = [r for f in files for r in csv.DictReader(f.open())]
    return {k: set(r[k] for r in old) for k in ('site_id','huc8','activity')}


def station(st):
    return fetch(st+'_station','Station',dict(statecode='US:'+st,providers='STORET',
                 characteristicName=CHARS[0],**DATES))


def results(item):
    key,agency,ids = item
    return fetch(key,'Result',dict(providers=agency,siteid=ids,characteristicName=CHARS,
                                     dataProfile='basicPhysChem',**DATES))


def batches():
    # Retry coverage for the three incomplete NWIS batches with smaller groups.
    for entry in json.loads((OLD/'blind/unavailable_requests.json').read_text()):
        ids = entry['sites']
        for i in range(0,len(ids),4):
            yield entry['request'][:2]+'_usgs_%03d'%i, 'NWIS', ids[i:i+4]
    old = old_ids()
    for st in STATES:
        f=CACHE/(st+'_station.zip')
        if not f.exists(): continue
        eligible = {}
        for r in read(f):
            h = r['Location_HUCEightDigitCode']
            sid = r['Location_Identifier']
            if r['Location_Type'] not in ['Stream','River/Stream']: continue
            if len(h)!=8 or not h.isdigit() or h in old['huc8'] or sid in old['site_id']: continue
            if not (r['Location_Latitude'] and r['Location_Longitude']): continue
            eligible[sid] = h
        # Hold out full new watersheds. Balance breadth and request volume.
        def order(sid): return hashlib.sha256(('Conrad08|'+sid).encode()).hexdigest()
        sites=sorted(eligible,key=order)
        distinct={}
        for sid in sites: distinct.setdefault(eligible[sid],sid)
        chosen=list(distinct.values())
        chosen.extend(s for s in sites if s not in chosen)
        chosen=chosen[:32]
        for i in range(0,len(chosen),16):
            yield st+'_wqx_%03d'%i,'STORET',chosen[i:i+16]


def manifest():
    meta={f.name:dict(url=f.with_suffix(".url").read_text().strip(),sha256=sha(f)) for f in sorted(CACHE.glob('*.zip'))}
    missing=[p.name for p in sorted(CACHE.glob("*.url")) if not p.with_suffix(".zip").exists()]
    (ROOT/'data/transfer_sources.json').write_text(json.dumps(dict(files=meta,unavailable=missing),indent=2)+'\n')


if __name__ == '__main__':
    with ThreadPoolExecutor(max_workers=2) as pool:
        if 'stations' in sys.argv:
            list(pool.map(station,STATES))
        if 'results' in sys.argv:
            list(pool.map(results,batches()))
    manifest()
