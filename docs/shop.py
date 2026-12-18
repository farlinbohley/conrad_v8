"""Create an editable print HTML file. QR paths use ReportLab's QR encoder."""
from pathlib import Path
from taobao import Q, tb
from urllib.parse import quote
from reportlab.graphics.barcode.qr import QrCodeWidget
ROOT=Path(__file__).resolve().parent
icon='<svg viewBox="0 0 38 30"><path stroke="#006c68" d="M2 11Q9 2 18 10T36 9M2 21Q9 12 18 20T36 19" stroke-width="4.5" fill="none" stroke-linecap="round"/></svg>'
def link(url,title,detail):
    m=QrCodeWidget(url).qr
    m.make()
    n=m.getModuleCount()
    d=''.join(f'M{x+4},{y+4}h1v1h-1z' for y in range(n) for x in range(n) if m.isDark(y,x))
    svg=f'<svg shape-rendering="crispEdges" viewBox="0 0 {n+8} {n+8}"><path fill="#112e3b" d="{d}"/></svg>'
    return f'<a class="qr" href="{url}">{svg}<span><b>{title}</b><small>{detail}</small></span></a>'
pdf='https://save.0531yun.com/'+quote('产品使用说明书/普通型产品/水产水质/RS-PHEC5-N01-3一体式五要素变送器用户手册.pdf')
html=(ROOT/'shop_template.html').read_text().replace('@@ICON@@',icon).replace('@@PDF@@',pdf)
for k,q in Q.items():
    html=html.replace('@@tb_'+k+'@@',tb(q))
for name,url,label,desc in [('PRICE',tb(Q['probe']),'淘宝搜探头','选 RS485 水质 K=1'),
                            ('BOARD',tb(Q['board']),'淘宝搜屏幕','选 4.3B 带壳'),
                            ('MANUAL','https://weixuesm.tmall.com/','微雪天猫店','店内咨询 28141')]:
    html=html.replace('@@'+name+'@@',link(url,label,desc))
assert '@@' not in html
(ROOT/'Shenzhen.html').write_text(html)
