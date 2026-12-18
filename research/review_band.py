"""Prespecify an additional review threshold using only the pre-2025 development folds.
No changes to V8.0 coefficients, features, or standard threshold.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import json
import numpy as np
import pandas as pd
from field_model import ROOT,OUT,DATA,digest,counts
from field_release import config,check,LOCK,cutoff
from enhance import XCV,DTYPE
from season import DIR
from train import CV


def run():
    check()
    selected={};rows=[]
    for mode,spec in config()['models'].items():
        path={'seasonal':DIR,'expanded':XCV,'core':CV}[spec['pool']]/(mode+'.csv.gz')
        cv=pd.read_csv(path,dtype=DTYPE)
        assert cv.year.max()<=2024
        p=sum(w*cv[k] for k,w in spec['weights'].items())
        positive=cv.high.eq(1)
        edges=[]
        for panel in ['basin','time']:
            z=p[cv.panel.eq(panel)&positive].to_numpy()
            value=np.sort(z)[len(z)-int(np.ceil(.85*len(z)))]
            edges.append(float(value))
        review=min(float(np.floor(1000*min(edges))/1000.),cutoff(mode))
        selected[mode]=review
        for panel in ['basin','time']:
            ix=cv.panel.eq(panel)
            for title,cut in [('standard',cutoff(mode)),('review',review)]:
                stats=counts(cv.loc[ix,'high'],p[ix],cut)
                rows.append(dict(mode=mode,panel=panel,setting=title,cutoff=cut,**stats))
                if title=='review':assert stats['recall']>=.85-1e-12
    protocol=dict(standard=digest(LOCK),date_range='2025-01-01 through 2026-12-11',
          selection='At most 40 sites per state, diverse basins first then stable SHA256 rank. No training, V7 archive or first transfer HUC/site IDs. Compare the identical matched future rows.',
          primary='US route with frozen station profiles through 2024-12-17 where available, map otherwise. Compare standard against additional review band. Report accuracy, recall, false positives and profile coverage. Secondary study without weather. No refitting.',
          formula='Largest cutoff rounded down to 0.001 meeting at least 85% pooled recall separately in both historical development designs, capped at the existing cutoff.',
          sha256={str(f.relative_to(ROOT)):digest(f) for f in [Path(__file__),ROOT/'research/regions.py',ROOT/'research/us_local.py',DATA/'regional_candidates.csv']},
          review=selected)
    dest=OUT/'review.json'
    content=json.dumps(protocol,indent=2)+'\n'
    if dest.exists() and dest.read_text()!=content:raise ValueError('Do not change the frozen review thresholds.')
    dest.write_text(content)
    pd.DataFrame(rows).to_csv(OUT/'review_development.csv',index=False)
    print(selected,digest(dest))

if __name__=='__main__':run()
