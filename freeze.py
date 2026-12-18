"""Freeze profile choices, thresholds, data hashes and deployment routing before evaluation."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from field_model import ROOT,DATA,OUT,digest,fields
from field_release import LOCK,MODES
from enhance import compare,XDIR,DTYPE,quality,core,WHICH,INDEX
from season import DIR,SEASON,DX,COLUMNS
from train import FITS


def freeze():
    chosen=compare()
    comp=pd.read_csv(OUT/'comparison.csv')
    extras=[]
    for mode in ['station_wet','station_dry']:
        spec=json.loads((DIR/(mode+'.json')).read_text())
        cv=pd.read_csv(DIR/(mode+'.csv.gz'),dtype=DTYPE)
        assert core(mode)[0][INDEX+WHICH].equals(cv[INDEX+WHICH])
        q,rows=quality(cv,spec)
        mask=comp['mode'].eq(mode)
        if q<=comp.loc[mask,'development_objective'].max()+.002:
            raise ValueError('Seasonal complexity did not justify the lookup table')
        comp.loc[mask,'selected']=False
        chosen[mode]=('seasonal',spec)
        extras.extend(dict(mode=mode,pool='seasonal',selected=True,development_objective=q,cutoff=spec['cutoff'],
                             n_train=spec['n_train'],**r) for r in rows)
    comparison=pd.concat([comp,pd.DataFrame(extras)],ignore_index=True)
    comparison.to_csv(OUT/'candidates.csv',index=False)
    files=[ROOT/p for p in ['field_model.py','field_release.py','context_model.py','train.py','enhance.py','season.py','freeze.py']]
    files.extend(DATA/p for p in ['train.csv','additional.csv','archive.csv','transfer.csv'])
    files.extend([OUT/'candidates.csv',XDIR/'sites.csv',DIR/'seasons.csv'])
    entries={}
    for mode in MODES:
        pool,spec=chosen[mode]
        root={'core':FITS,'expanded':XDIR,'seasonal':DIR}[pool]
        entries[mode]=dict(pool=pool,directory=str(root.relative_to(ROOT)),**spec)
        assert abs(sum(spec['weights'].values())-1.)<1e-8
        assert set(spec['inputs'])<=set(COLUMNS)
        files.extend(root/f"{mode}-{k.replace(':','-')}.ubj" for k in spec['weights'])
        print(mode,pool,spec['n_train'],spec['cutoff'])
    lock=dict(version='8.0',threshold='strictly above 235 per 100 mL',through='2024-12-17',slots=COLUMNS,
             policy=dict(default='full_dry',rain='prior 1, 2, 3 and 7 complete local days, all required',
             location='Optional USGS station history when known. US coordinates otherwise. Omit both for field demo.',
             selection='Greedy ensemble on matching forward observations. 70% basin and 30% time. Expanded must improve objective by 0.001, seasonal by 0.002.',
             primary='Unseen US watersheds, transfer complete cases. Compare V7 to V8 map_wet using identical inputs. Also report full_wet and full_dry without location.',
             device='Withhold measurements outside 0–45 C, 2–12 pH, 1–<2000 uS/cm. All complete archived records remain in scientific comparisons.'),
             models=entries,hashes={str(f.relative_to(ROOT)):digest(f) for f in sorted(files)})
    serialized=json.dumps(lock,indent=2,ensure_ascii=False)+'\n'
    if LOCK.exists() and LOCK.read_text()!=serialized:raise ValueError('This release is frozen. Use a new directory for new experiments.')
    LOCK.write_text(serialized)
    print('lock',digest(LOCK))
if __name__=='__main__':freeze()
