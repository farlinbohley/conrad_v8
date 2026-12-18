"""Offline HTML reading copies from the small subset of Markdown in the project notes."""
from html import escape as esc
from pathlib import Path
import re
ROOT=Path(__file__).resolve().parents[1]
def inline(s):
    s=esc(s).replace('SOURCES.md','Sources.html').replace('Model.md','Model.html')
    def link(m):
        title,url=m.groups()
        assert url.startswith(('https://','../','data/','results/','regional/','hardware/')) or url.split('#')[0].endswith('.html')
        return '<a href="'+url+'">'+title+'</a>'
    s=re.sub(r'\[([^\]]+)\]\(([^)]+)\)',link,s)
    return re.sub(r'\*\*([^*]+)\*\*',r'<strong>\1</strong>',s)

def convert(src):
    out=[];index=[];inside=False
    for block in src.strip().split('\n\n'):
        lines=block.strip().splitlines()
        if not lines:continue
        if block.startswith('# '):continue
        if block.startswith('## '):
            if inside:out.append('</article>')
            n=len(index)+1
            title=inline(block[3:])
            index.append(f'<a href="#part{n}">{n:02}　{title}</a>')
            out.append(f'<article class="paper" id="part{n}"><div class="over">SECTION　/　{n:02}</div><h2>{title}</h2>')
            inside=True
        elif block.startswith('### '):out.append('<h3>'+inline(block[4:])+'</h3>')
        elif block.startswith('|'):
            table=[]
            for n,line in enumerate(lines):
                if n==1:continue
                cells=[v.strip() for v in line.strip('|').split('|')]
                if n==0:size=len(cells)
                assert size==len(cells)
                row='<tr>'
                for i,v in enumerate(cells):
                    el='th' if not n or not i else 'td'
                    row+=f'<{el}>'+inline(v)+f'</{el}>'
                table.append(row+'</tr>')
            out.append('<div class="scroll" tabindex="0"><table><thead>'+table[0]+'</thead><tbody>'+''.join(table[1:])+'</tbody></table></div>')
        elif re.match(r'^(?:- |\d+\. )',block):
            el='ul' if block.startswith('- ') else 'ol'
            out.append('<'+el+'>'+''.join('<li>'+inline(re.sub(r'^(?:- |\d+\. )','',line))+'</li>' for line in lines)+'</'+el+'>')
        else:out.append('<p>'+inline(block)+'</p>')
    if inside:out.append('</article>')
    return ''.join(index),''.join(out)

def render(stem):
    name='SOURCES' if stem=='Sources' else 'Model'
    title='Sources and credits' if name=='SOURCES' else 'Model evidence and limits'
    toc,notes=convert((ROOT/(name+'.md')).read_text())
    css=(ROOT/'prototype/style.css').read_text()
    style="""
.wrap{max-width:1020px}header a{color:#9de6d5}.top{justify-content:space-between}
article.paper{scroll-margin:18px;overflow-wrap:anywhere;padding:clamp(17px,3.2vw,35px)}
ol,ul{padding-left:22px;margin:15px 0}li{margin:10px 0}
h3{font-size:22px;letter-spacing:-.02em;margin:28px 0 7px;line-height:1.23}
article p,li{line-height:1.6;color:#3a515c}b,strong{color:var(--navy)}
table{white-space:normal}th,td{text-align:left;padding:10px;min-width:78px;overflow-wrap:normal}
td:first-child,th:first-child{min-width:142px}th:nth-child(2){min-width:100px}
.wrap .list{display:flex;flex-wrap:wrap;gap:10px 22px;margin:11px 0 26px}
.list a{font-size:15px}
#heading{margin-top:30px}.top a{font-size:14px}.top{padding:16px 0;gap:10px;flex-wrap:wrap}
@media(max-width:540px){.top .mark{width:100%}.top{row-gap:12px}.wrap{width:calc(100% - 24px)}article p,li{font-size:15px}}
@media print{tr,li{break-inside:avoid}.scroll{overflow:visible}th,td,th:first-child,th:nth-child(2){min-width:0;padding:4px;font-size:10px}.list{display:none!important}}
"""
    label='RESEARCH NOTES' if name=='Model' else 'REFERENCE'
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'">
<title>Conrad Field · {title}</title><style>{css}{style}</style></head>
<body><header><div class="wrap top"><div class="mark">Conrad Field <small>V8.1</small></div><a href="../Conrad%20V8.html">Demo</a><a href="Guide.html">Build</a><a href="Model.html">Evidence</a><a href="Sources.html">Sources</a></div></header>
<main class="wrap"><div id="heading" class="over">{label}　/　DECEMBER 2026</div><h1>{title}</h1><div class="list">{toc}</div>
{notes}<footer><a href="{name}.md" download>Save Markdown ↓</a><a href="#heading">Back to top ↑</a></footer></main></body></html>
"""
if __name__=='__main__':
    for file in ['Model','Sources']:
        (ROOT/(file+'.html')).write_text(render(file))
