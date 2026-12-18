"""Retry only timed-out historical requests in smaller batches. Skip already fetched data."""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
from expand import DATA, groups, get, c

def retry(provider):
    selected=pd.read_csv(DATA/'additional_stations.csv',dtype={'site_id':str,'st':str})
    todo=[]; remaining=[]
    for key,agency,batch in groups(selected):
        if agency!=provider or (c.CACHE/(key+'.zip')).is_file(): continue
        for start in range(0,len(batch),7):
            todo.append((key+'_sub_%03d'%start,agency,batch[start:start+7]))
    print('retry',provider,len(todo),flush=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        for arg,path in zip(todo,pool.map(get,todo)):
            if path is None: remaining.append(arg)
    for key,agency,batch in remaining:
        for start in range(0,len(batch),3):
            get((key+'_part_%03d'%start,agency,batch[start:start+3]))
    files={p.name:dict(sha256=c.sha(p),url=p.with_suffix('.url').read_text().strip()) for p in sorted(c.CACHE.glob('*.zip'))}
    unavailable=[p.stem for p in sorted(c.CACHE.glob('*.url')) if not p.with_suffix('.zip').is_file()]
    (DATA/'additional_sources.json').write_text(json.dumps(dict(files=files,unavailable=unavailable),indent=2)+'\n')
if __name__=='__main__':
    for p in sys.argv[1:]: retry(p)
