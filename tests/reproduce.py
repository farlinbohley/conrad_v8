"""Replay the published studies and regenerate offline pages in a throwaway copy. No network or board."""
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

ROOT=Path(__file__).resolve().parents[1]
STEPS=[
    'evaluate.py',
    'research/us_local.py pilot','research/us_local.py regional',
    'research/lao_test.py','research/hk_study.py','research/portable_history.py','research/review_report.py regional',
    'research/hardware_effect.py','research/field_check.py','research/field_budget.py',
    'research/adaptation.py','research/adapt_results.py','research/optical.py',
    'regional/local.py','research/capacity.py study',
    'research/agency_eval.py study','research/agency_sensitivity.py',
    'research/price_regions.py',
    'prototype/pack.py','prototype/examples.py','prototype/app.py',
    'regional/build.py','pilot/build.py','installer/build.py','docs/cart.py','docs/notes.py'
]

def play(tmp):
    start=monotonic()
    def ignore(folder,names):
        rel=Path(folder).relative_to(ROOT)
        result={name for name in names if name in {'__pycache__','.DS_Store','development'} or name.endswith(('.part','.log','.pyc','.url'))}
        if rel==Path('research'):
            result.update(n for n in names if not n.endswith('.py') and n not in {'raw','regions'})
        if rel in {Path('research/raw'),Path('research/regions')}:
            result.update(n for n in names if n not in {'04_station.zip','18_station.zip','51_station.zip','12_station.zip','27_station.zip'})
        return result
    work=tmp/'conrad_v8'
    shutil.copytree(ROOT,work,ignore=ignore)
    # Compare only files actually written in the copy. Nothing in the original release is changed.
    def files():
        return {p:p.stat().st_mtime_ns for p in tmp.rglob('*') if p.is_file() and '__pycache__' not in p.parts}
    before=files()
    for step in STEPS:
        print(f'[{monotonic()-start:5.1f}s] {step}',flush=True)
        done=subprocess.run([sys.executable,*shlex.split(step)],cwd=work,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        if done.returncode:
            print(done.stdout[-1800:].decode(errors='replace'))
            done.check_returncode()
    changed=[];different=[]
    for p,stamp in files().items():
        # Fold caches are optional intermediates, excluded from the download.
        if 'development' in p.relative_to(tmp).parts or stamp==before.get(p):continue
        name=p.relative_to(tmp)
        changed.append(name)
        original=ROOT.parent/name
        if not original.exists() or p.read_bytes()!=original.read_bytes():
            different.append(str(name))
    print(f'Recreated {len(changed)} outputs in {monotonic()-start:.1f}s')
    if different:
        raise ValueError('Byte differences, check platform and numerical versions: '+', '.join(different))
    assert len(changed)>45
    print('Replayed reports, tables, portable model, example data and pages agree byte for byte.')
if __name__=='__main__':
    if len(sys.argv)==2:
        work=Path(sys.argv[1]).resolve()
        if work.is_relative_to(ROOT):
            raise SystemExit('Choose a directory outside the source tree.')
        work.mkdir(exist_ok=False)
        play(work)
    elif len(sys.argv)==1:
        with TemporaryDirectory(prefix='conrad-replay-') as d:
            play(Path(d))
    else:
        raise SystemExit('Usage: python tests/reproduce.py [new_directory_to_keep]')
