"""Generate the phone-friendly offline checklist. Only seller links leave the file."""
from pathlib import Path
from html import escape
import csv,json
from taobao import Q,tb,messages
folder=Path(__file__).resolve().parent
def comparisons():
    def rows(name):
        with (folder.parent/'results'/('prices_'+name+'.csv')).open(encoding='utf8') as f:
            return list(csv.DictReader(f))
    ranks=rows('rank')
    flags=rows('flags')
    paired=rows('paired')
    groups=['AZ','FL','IN','MN']
    out={}
    for method,regions in [('device',['B','James','VA','networks',*groups]),
                           ('returning',['VA','networks','LAO']),('other',['networks','LAO'])]:
        for region in regions:
            name=method+'_'+region
            rank={r['probe']:r for r in ranks if r['region']==region and r['method']==method}
            core=rank['full']
            result={k:int(core[k]) for k in ('n','events','slots')}
            result['method']=method
            result['limit']={k:float(r['caught']) for k,r in rank.items()}
            interval=next((r for r in paired if r['method']==method and r['region']==region and r['left']=='full'),None)
            if interval:
                result['ci']=[round(float(interval[k]),1) for k in ['estimate','lower','upper']]
            subset=groups if region=='networks' else [region]
            if method=='device':
                for band in ('standard','review'):
                    result[band]={}
                    for probe in rank:
                        data=[r for r in flags if r['region'] in subset and r['band']==band and r['probe']==probe]
                        assert len(data)==len(subset)
                        sums={k:sum(int(r[k]) for r in data) for k in ['available','unscored_high','n','positives','alerts','tp']}
                        assert sums['n']==result['n'] and sums['positives']==result['events']
                        result['available']=sums['available']
                        result['unscored_high']=sums['unscored_high']
                        result[band][probe]=[sums['tp'],sums['alerts']]
            else:
                result['available']={'LAO':762,'VA':2104,'networks':1577}[region]
                result['unscored_high']={'LAO':492,'VA':494,'networks':584}[region]-result['events']
            out[name]=result
    return json.dumps(out,separators=(',',':'))
items=[
('Renke 5-in-1 water probe', '建大仁科 RS-PHEC5-N01-3','560','560',
 'Select <b>RS485 型 · 水质 · K=1</b> (1–2,000 µS/cm). Ask for EC at 25°C and actual water temperature. The phone version, K=10, a soil sensor and a TDS pen are incompatible.',
 ['probe'],[('Register table','https://www.rkckth.com/product/qbcp/4832.html?id=214'),('¥560 reference','https://www.instrument.com.cn/netshow/SH104639/C398560.htm')],[0,1]),
('Waveshare touchscreen','微雪 ESP32-S3-Touch-LCD-4.3B-BOX','240.74','240.74',
 'Choose <b>SKU 28141</b> with case, N16R8, 800 × 480, RS485 and matching terminal plugs. The 4.3B without case (27848) also fits. Confirm the letter B. Ask whether a data cable is included.',
 ['board'],[('Waveshare on Tmall','https://weixuesm.tmall.com/'),('Board specifications','https://docs.waveshare.net/ESP32-S3-Touch-LCD-4.3B/'),('Price reference','https://shop.aerpu.com/product/esp32-s3-touch-lcd-4-3b-box/')],[2]),
('Protected portable supply','12 V 稳压直流移动电源 · 常开','100','200',
 'Choose a finished, enclosed, regulated <b>12 V DC</b> output rated for at least 2 A, with a matching charger and a switch. Verify that small loads keep it awake. Get the plug size and polarity in writing before ordering the harness.',
 ['power'],[],[3]),
('Prewired harness & tools','带保险分线束 · 接线盒 · 数据线','45','90',
 'Send the seller page 2 of the wiring PDF. Ask for an insulated fused Y harness built to match the supply and plugs, labelled polarity and strain relief. Include a dry junction box, matching USB-C data cable and small terminal screwdriver.',
 ['wire','case','usb','tools'],[],[4]),
('Checks & storage','校验液 · 电极保存液 · 冲洗用品','45','100',
 'Select only the supplies named for this build, listed above group 1. For the combo check what comes in the box and get compatible ready-to-use checks for pH 4.01, 6.86, 9.18 and EC 1413 µS/cm as needed, approved storage solution, deionized rinse water and separate cups. Follow the supplier’s handling and storage directions with a teacher.',
 ['ph','ec','store','wash'],[],[])]
def keyword(k):
    return f'<div class="search"><a target="_blank" rel="noreferrer" href="{tb(Q[k])}">{escape(Q[k])} ↗</a><button type="button" data-copy="{escape(Q[k])}">Copy</button></div>'
def message(i):
    return f'<details><summary>{["Probe seller message","Compatibility follow-up","Screen seller message","Power seller message","Harness seller message","pH probe seller message","EC probe seller message","Temperature probe seller message"][i]}</summary><p lang="zh-CN">{messages[i]}</p><button type="button" data-copy="{messages[i]}">Copy Chinese message</button></details>'
alternatives=[
items[0],
('Water pH + temperature', '建大仁科 RS-PH-N01-3','290','290',
 'Select the water pH and measured temperature RS485 version. On the display select <b>pH + temp</b>. Keep the pH checks and storage supplies. Omit the EC standard. This build cannot measure conductivity.',
 ['less'],[('Manufacturer','https://www.rkckth.com/product/qbcp/shuizhi/zxsszjcbsq/1631.html?id=214'),('¥290 reference','https://www.instrument.com.cn/netshow/SH104639/C399329.htm')],[5]),
('Water EC + temperature', '建大仁科 RS-EC-N01-3 · K=1','300','300',
 'Select the K=1 (1–2,000 µS/cm) RS485 probe and confirm EC normalized to 25 °C. On the display choose <b>EC K=1 + temp</b>. Keep EC checks and rinse supplies. The reference is for the series and may differ by variant.',
 ['ecProbe'],[('Manufacturer','https://www.rkckth.com/product/qbcp/shuizhi/zxsszjcbsq/1630.html'),('¥300 series reference','https://m.instrument.com.cn/netshow/SH104639/C399071.html')],[6]),
('Temperature demonstration','建大仁科 RS-WD-N01-2-1 · 防水测头','','',
 'Only order a variant with a manufacturer-confirmed immersible tip and compatible register order. Keep the transmitter dry. Choose <b>Temperature</b> on the screen. No pH or EC checks are needed. Include a reference thermometer. Under ¥500 is an unconfirmed target. An ordinary USB temperature sensor will not fit.',
 ['temp'],[('Manufacturer','https://www.rkckth.com/product/qbcp/dwendu/rs485x/189.html')],[7])]

def card(i,v):
    name,zh,low,high,desc,queries,links,m=v
    amount=('¥'+low+('–'+high if high!=low else '')) if low else 'Get quote'
    return f"""<article><div class="row"><label><input type="checkbox" id="got{i}"> <span>{i+1:02d}  /  {name}</span></label><b>{amount}</b></div>
    <h2 lang="zh-CN">{zh}</h2><p>{desc}</p>
    {''.join(map(keyword,queries))}
    {''.join(map(message,m))}
    <div class="row links">{' '.join(f'<a target="_blank" rel="noreferrer" href="{link}">{label} ↗</a>' for label,link in links)}
    <label class="quote">Your total ¥ <input id="q{i}" data-lo="{low}" data-hi="{high}" type="number" min="0" max="99999" step=".01" inputmode="decimal" placeholder="Quote"></label></div></article>"""
variants=''.join('<template id="option'+str(i)+'">'+card(0,v)+'</template>' for i,v in enumerate(alternatives))
template=(folder/'cart_template.html').read_text()
out=template.replace('@@ITEMS@@',variants+'<div id="sensor"></div>'+''.join(card(i,v) for i,v in enumerate(items[1:],1))).replace('@@CHEAP@@',keyword('less')+keyword('ecProbe')+keyword('temp'))
out=out.replace('@@COMPARISON@@',comparisons()).replace('@@COMPARE_JS@@',(folder/'compare.js').read_text())
assert '@@' not in out
(folder.parent/'Taobao.html').write_text(out)
