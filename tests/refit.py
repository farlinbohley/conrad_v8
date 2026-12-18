"""Optional slow test. Refit all models in a new temporary folder, then compare release digests."""
from hashlib import sha256
from pathlib import Path
import shutil
import sys
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
STEPS = [
    ('train.py', 'lock.json'),
    ('context_model.py', 'station/lock.json'),
    ('enhance.py', 'comparison.csv'),
    ('season.py', 'seasonal/seasons.csv'),
    ('freeze.py', 'release.json'),
    ('research/review_band.py', 'review.json'),
    ('research/compact.py', 'compact/lock.json'),
]
def refit(folder):
    t0 = time.monotonic()
    for p in ROOT.glob('*.py'):
        shutil.copy2(p, folder/p.name)
    (folder/'research').mkdir()
    for p in (ROOT/'research').glob('*.py'):
        shutil.copy2(p, folder/'research'/p.name)
    shutil.copytree(ROOT/'data', folder/'data')
    (folder/'results').mkdir()
    mismatches=[]
    for command, target in STEPS:
        print(f'Running {command} after {time.monotonic()-t0:.1f}s', flush=True)
        subprocess.run([sys.executable,'-u',command],cwd=folder,check=True)
        original = ROOT/'results'/target
        fresh = folder/'results'/target
        ident = sha256(fresh.read_bytes()).hexdigest()
        if ident!=sha256(original.read_bytes()).hexdigest():
            mismatches.append(target)
        print(f'{target}  {ident}  {"differs" if target in mismatches else "identical"}',flush=True)
    for p in (ROOT/'results').rglob('*.ubj'):
        out=folder/p.relative_to(ROOT)
        if not out.is_file() or p.read_bytes()!=out.read_bytes():
            mismatches.append(p.name)
    if mismatches:
        raise RuntimeError('Check Python, numerical libraries and platform. Files differ: '+', '.join(mismatches))
    print(f'All {len(STEPS)} checkpoints and {len(list((folder/"results").rglob("*.ubj")))} model files reproduced byte for byte in {time.monotonic()-t0:.1f}s')
if __name__=='__main__':
    if len(sys.argv)==2:
        work=Path(sys.argv[1]).resolve()
        work.mkdir(exist_ok=False)
        refit(work)
    elif len(sys.argv)==1:
        with tempfile.TemporaryDirectory(prefix='conrad-refit-') as temp:
            refit(Path(temp))
    else:
        raise SystemExit('Usage: python tests/refit.py [new_directory_to_keep]')
