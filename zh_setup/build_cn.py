"""Build an offline Chinese UI with the same checked payload and serial operations as USB.html."""
import base64
from pathlib import Path
import re
import sys
from html import escape
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT))
from installer import build

def render():
    original=build.render()
    if original!=(ROOT/'USB.html').read_text():
        raise ValueError('Original installer and its sources do not match')
    script=original[original.index('<script id="payload"'):]
    section=original.split('<details><summary>Open-source notices</summary>',1)[1].split('</details>',1)[0]
    # All port access, validation, erase choices, flash, replay, log and export
    # routines stay in the original installer. Only the text display is localized.
    source="$('status').textContent=s;"
    assert script.count(source)==1
    translated="$('status').textContent=cn(s);$('status').title=s;"
    assert script.count('const driver=')==1
    script=script.replace(source,translated).replace('const driver=',(HERE/'messages.js').read_text()+'\nconst driver=')
    pdf=re.search(r'combo manual V1.3\]\((https:[^)]+)\)',(ROOT/'SOURCES.md').read_text())[1]
    fields=dict(APP=script,NOTICES=section,DIAGRAM=(HERE/'wire.svg').read_text(),
                MANUAL=escape(pdf),BUILD=re.search(r'id="build">([^<]+)',original)[1])
    for name in ['setup','check','replay']:
        fields[name.upper()]='data:image/png;base64,'+base64.b64encode((ROOT/'docs'/(name+'.png')).read_bytes()).decode()
    result=re.sub('@@([A-Z]+)@@',lambda x:fields[x[1]],(HERE/'page.html').read_text())
    assert '@@' not in result
    return result

if __name__=='__main__':
    output=ROOT/'USB_CN.html'
    output.write_text(render())
    print(output.name,output.stat().st_size)
