"""Build one local install/export page. No USB or network I/O."""
from pathlib import Path
from base64 import b64encode
from hashlib import md5,sha256
import json,html,re

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
FW=BASE/'firmware'
VENDOR=HERE/'vendor'
DIGEST='d6a4b0b7c9b747a7370cfa976164a962f56332d5faa7c3b45cdb95a2a8b1d456'

def render():
    manifest=json.loads((FW/'manifest.json').read_text())
    driver=(VENDOR/'bundle.js').read_bytes()
    if sha256(driver).hexdigest()!=DIGEST: raise ValueError('Unexpected esptool-js bundle')
    sources=BASE/'hardware'/'ConradField'
    for name,sha in manifest['source'].items():
        if sha256((sources/name).read_bytes()).hexdigest()!=sha:
            raise ValueError(f'Recompile firmware first. Changed file {name}')
    files=manifest['images']
    if [a['address'] for a in files]!=[0,32768,57344,65536]:raise ValueError('Flash offsets')
    for f,stop in zip(files,[32768,36864,65536,65536+3145728]):
        raw=(FW/f['name']).read_bytes()
        if len(raw)!=f['bytes'] or len(raw)%4 or f['address']+len(raw)>stop or sha256(raw).hexdigest()!=f['sha256']:
            raise ValueError(f['name'])
        f.update(data=b64encode(raw).decode(),md5=md5(raw).hexdigest())
    notices='esptool-js 0.7.1 • Espressif Systems • unmodified npm bundle.js\nhttps://github.com/espressif/esptool-js\n'
    for lib in ['esptool-js','pako','atob-lite']:
        notices+='\n'+lib+'\n'+(VENDOR/(lib+'.txt')).read_text()+'\n'
    header=re.search(r'return "(sequence,local_time,[^"]+)";',(sources/'Log.h').read_text()).group(1)
    data=dict(build=manifest['build'],images=files,header=header)
    fields=dict(PAYLOAD=json.dumps(data,separators=(',',':')),DRIVER=b64encode(driver).decode(),
                USB=(HERE/'usb.js').read_text(),TAG=manifest['build'],NOTICES=html.escape(notices))
    return re.sub('@@([A-Z]+)@@',lambda m:fields[m[1]],(HERE/'template.html').read_text())
if __name__=='__main__':
    target=BASE/'USB.html'
    target.write_text(render())
    print(target.name,target.stat().st_size)
