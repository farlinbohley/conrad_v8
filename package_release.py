"""Build deterministic offline archives in the parent folder. Never package other projects or local pilot logs."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED
import argparse
import subprocess
import sys

ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent
PAGES={'Guide.html','Markets.html','Model.html','Pilot.html','Regional.html','Sources.html','Taobao.html','USB.html'}
NOTES={'README.md','Model.md','SOURCES.md','verify.py'}
TESTS={'native.py','mock_hal.h','board.cpp','screen.cpp','probe.cpp','merge.cjs','field.cjs'}
ROOT_CODE={'field_model.py','context_model.py','enhance.py','evaluate.py','field_extension.py','field_release.py','freeze.py',
           'season.py','train.py','package_release.py','requirements.txt'}
def include(rel,full):
    parts=rel.parts
    if any(q.startswith('.') or q in {'__pycache__','development','node_modules'} for q in parts):return False
    f=rel.name;ext=rel.suffix
    if ext in ('.log','.part','.pyc','.url','.bak'):return False
    if len(parts)==1:return f in PAGES|NOTES or (full and f in ROOT_CODE)
    d=parts[0]
    if d=='output':return str(rel) in ['output/pdf/Markets.pdf','output/pdf/Shenzhen.pdf']
    if d=='hardware':return ext in {'.ino','.cpp','.h','.txt','.py'}
    if d in {'licenses','installer','firmware'}:return ext in {'.txt','.zip','.bin','.json','.js','.py','.html'}
    if d=='docs':return (ext=='.png' and f!='lab-2.png') or (full and ext in {'.py','.cjs','.js','.html'})
    if d=='prototype':return f in ['packed.json','engine.js'] or (full and ext in {'.py','.js','.html','.css'})
    if d=='regional':
        return f in {'protocol.json','audit.js','quota.js','other.js','template.csv','example_laos.csv','example_virginia.csv'} or (full and ext in {'.py','.js','.html'})
    if d=='pilot':return f=='merge.js' or (full and ext in {'.py','.js','.html'})
    if d=='tests':return f in TESTS or (full and ext in {'.py','.cjs','.cpp','.h'})
    if d=='data':
        if f=='firmware_sites.csv':return True
        return full and (ext in {'.json','.csv'} or f.endswith('_prcp.dly.gz'))
    if d=='research':
        if not full:return False
        if len(parts)==2:return ext=='.py'
        if len(parts)!=3:return False
        return (parts[1] in {'raw','additional','regions','james','virginia','reserve','agency'} and ext=='.zip') or (parts[1]=='lao' and ext=='.tab') or (parts[1]=='power' and ext=='.json')
    if d=='results':
        if full:return ext in {'.csv','.ubj','.json'} or str(rel)=='results/compact/folds.csv.gz'
        if str(rel)=='results/compact/lock.json':return True
        return len(parts)==2 and ext in {'.csv','.json'} and not f.endswith(('_predictions.csv','_calibration.csv'))
    return False

def package(full,dest):
    name='Conrad_V8_'+('Project' if full else 'Field')
    entries={'Conrad V8.html':BASE/'Conrad V8.html'}
    for p in sorted(ROOT.rglob('*')):
        if p.is_symlink() or not p.is_file():continue
        if not p.resolve().is_relative_to(ROOT):continue
        if include(p.relative_to(ROOT),full):entries['conrad_v8/'+p.relative_to(ROOT).as_posix()]=p
    def store(z,filename,content):
        info=ZipInfo(name+'/'+filename,(2026,12,16,0,0,0))
        info.external_attr=0o100644<<16
        info.create_system=3
        z.writestr(info,content,compress_type=ZIP_DEFLATED,compresslevel=6)
    result=dest/(name+'.zip')
    with TemporaryDirectory(dir=dest,prefix='.release-') as folder:
        path=Path(folder)/result.name
        checks=[]
        with ZipFile(path,'w') as z:
            for filename,p in entries.items():
                b=p.read_bytes()
                store(z,filename,b)
                checks.append(sha256(b).hexdigest()+'  '+filename+'\n')
            store(z,'CHECKSUMS.sha256',''.join(checks).encode())
        with ZipFile(path) as z:
            bad=z.testzip()
            if bad:raise ValueError('Bad ZIP member '+bad)
            if len(z.namelist())!=len(set(z.namelist())):raise ValueError('Duplicate filename')
        if result.exists():
            with ZipFile(result) as z:
                if name+'/CHECKSUMS.sha256' not in z.namelist():raise ValueError('Will not replace unrelated archive '+str(result))
        path.replace(result)
    print(f'{name}: {len(entries)} files, {result.stat().st_size:,} bytes, SHA-256 {sha256(result.read_bytes()).hexdigest()}',flush=True)

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--destination',type=Path,default=BASE)
    args=cli.parse_args()
    if not (ROOT/'field_extension.py').is_file():raise SystemExit('Requires Project edition.')
    subprocess.run([sys.executable,ROOT/'verify.py'],check=True)
    dest=args.destination.resolve()
    dest.mkdir(exist_ok=True,parents=True)
    for full in [False,True]:package(full,dest)
