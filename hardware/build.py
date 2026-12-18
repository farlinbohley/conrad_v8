"""Rebuild or package four verified Arduino images. This tool never opens a serial port."""
from pathlib import Path
import subprocess
import argparse
import json
import hashlib
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
OUT=ROOT/'firmware'
TARGET='esp32:esp32:esp32s3:USBMode=hwcdc,CDCOnBoot=cdc,FlashSize=16M,PSRAM=opi,PartitionScheme=app3M_fat9M_16MB'
PARTS=[('bootloader.bin',0,0x8000),('partitions.bin',0x8000,0x9000),('boot_app0.bin',0xe000,0x10000),('application.bin',0x10000,0x310000)]

def save(build):
    raw=(build/'ConradField.ino.merged.bin').read_bytes()
    app=build/'ConradField.ino.bin'
    assert len(raw)==16*1024*1024 and len(app.read_bytes())<=0x300000
    assert raw[0]==raw[0x10000]==233 and raw[0x8000:0x8002]==b'\xaa\x50'
    files=[]
    OUT.mkdir(exist_ok=True)
    for name,start,end in PARTS:
        if name=='boot_app0.bin':data=raw[start:end]
        else:
            src=app if name=='application.bin' else build/('ConradField.ino.'+name)
            data=src.read_bytes()
        assert start+len(data)<=end and data==raw[start:start+len(data)] and set(data)!={255}
        (OUT/name).write_bytes(data)
        files.append(dict(name=name,address=start,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
    tag=json.loads((ROOT/'prototype/packed.json').read_text())['id']
    assert tag.encode() in app.read_bytes()
    src={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted((HERE/'ConradField').iterdir()) if f.suffix in ['.ino','.cpp','.h']}
    info=dict(board='Waveshare ESP32-S3-Touch-LCD-4.3B-BOX 28141 or 4.3B 27848',core='esp32:esp32@3.3.7',build=tag,
              fqbn=TARGET,flash_mode='dio',flash_freq='80m',flash_size='16MB',images=files,source=src)
    (OUT/'manifest.json').write_text(json.dumps(info,indent=2)+'\n')
    print('Firmware',tag,[(f['name'],f['bytes']) for f in files])

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--compiled',type=Path,help='Package an existing Arduino build directory')
    args=cli.parse_args()
    if args.compiled:save(args.compiled)
    else:
        with TemporaryDirectory() as t:
            subprocess.run(['arduino-cli','compile','--jobs','4','--build-path',t,'--fqbn',TARGET,str(HERE/'ConradField')],check=True)
            save(Path(t))
