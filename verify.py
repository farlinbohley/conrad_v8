"""Read-only verification for the field and research editions. Requires Python 3.10+."""
from __future__ import annotations
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit,unquote
from functools import lru_cache
import csv
import json
import sys

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent
RELEASE = '71ed0456461566a19b7daea915b903df2ab2187fbd769c38f78c80a5150aa2a7'
TAG = '5a852e1aa446'

def require(condition, reason):
    if not condition:
        raise ValueError(reason)

def get(path):
    return json.loads((ROOT/path).read_text(encoding='utf8'))

def digest(path):
    return sha256(path.read_bytes()).hexdigest()

def expect(path, expected):
    if not path.is_file() or digest(path)!=expected:
        raise ValueError(f'Missing or changed file: {path.relative_to(BASE)}')

def csvrows(path):
    with (ROOT/path).open(encoding='utf8',newline='') as stream:
        yield from csv.DictReader(stream)

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.targets=[]
        self.anchors=set()
    def handle_starttag(self,tag,attrs):
        attr=dict(attrs)
        if attr.get('id'):self.anchors.add(attr['id'])
        for name in ('href','src'):
            url=attr.get(name)
            if not url or url.startswith('data:'):continue
            link=urlsplit(url)
            if link.scheme:
                require(name=='href' and link.scheme=='https','Unexpected resource '+url[:80])
            else:
                require(not link.netloc,'Remote resource')
                self.targets.append(link)

def pages():
    files=[BASE/'Conrad V8.html',*sorted(ROOT.glob('*.html'))]
    documents={}
    for file in files:
        h=Links()
        h.feed(file.read_text(encoding='utf8'))
        documents[file]=h
    count=0
    for file,doc in documents.items():
        for link in doc.targets:
            path=(file.parent/unquote(link.path)).resolve() if link.path else file
            require(path.is_relative_to(BASE) and path.is_file(),f'{file.name} → {link.path}')
            if path in documents and link.fragment:
                require(unquote(link.fragment) in documents[path].anchors,f'Unknown anchor {file.name} → {link.geturl()}')
            count+=1
    print(f'{len(files)} offline pages and {count} local links or resources verified')

def distribution():
    manifest=BASE/'CHECKSUMS.sha256'
    if not manifest.is_file():return
    entries=manifest.read_text(encoding='utf8').splitlines()
    for line in entries:
        h,name=line.split('  ',1)
        p=(BASE/name).resolve()
        require(p.is_relative_to(BASE),'Invalid checksum path')
        expect(p,h)
    print(f'{len(entries)} distributed files match the supplied checksums')

def firmware():
    from installer import build as usb
    f=get('firmware/manifest.json')
    model=get('prototype/packed.json')
    require(model['id']==f['build']==TAG,'Model identifier')
    require(len(model['heads'])==18 and len(model['sites'])==911,'Embedded profiles')
    require(TAG.encode() in (ROOT/'firmware/application.bin').read_bytes(),'Application mismatch')
    require(usb.render()==(ROOT/'USB.html').read_text(encoding='utf8'),'Rebuild the USB installer')
    require((ROOT/'prototype/packed.json').read_text(encoding='utf8').strip() in (BASE/'Conrad V8.html').read_text(encoding='utf8'),'Browser model mismatch')
    profiles=list(csvrows('data/firmware_sites.csv'))
    lookup={r['code']:r['site_id'] for r in profiles}
    require(len(profiles)==len(lookup)==len(set(lookup.values()))==911,'Ambiguous station code')
    require(lookup=={v[0]:v[1] for v in model['sites']},'Inconsistent directory')
    require(all(int(r['prior_count'])>=3 and int(r['last_year'])<=2024 for r in profiles),'Unexpected station history')
    p=get('results/parity.json')
    require(p['valid_comparisons']==sum(p['profiles'].values())==76690 and not any(p[lang]['changed_decisions'] for lang in ('cpp','js')),'Parity report')
    print(f'Build {TAG} verified against the packaged sketch, four images, USB page and 911 station codes')

@lru_cache(None)
def rows(name):
    return list(csvrows('results/'+name+'.csv'))

def row(file,**filters):
    matches=[r for r in rows(file) if all(r[k]==str(v) for k,v in filters.items())]
    require(len(matches)==1,(file,filters,'Unexpected row count',len(matches)))
    return matches[0]

def numbers(r,keys):
    return tuple(int(r[k]) for k in keys.split())

def metrics():
    tests=[]
    def check(file,expected,**keys):
        r=row(file,**keys)
        actual=numbers(r,'n tp fp fn')
        require(actual==expected,(keys,actual,expected))
        n,tp,fp,fn=actual
        require(n==tp+fp+fn+int(r['tn']) and tp+fn==int(r['positives']) and tp+fp==int(r['alerts']),'Confusion totals')
        for key,value in [('accuracy',(n-fp-fn)/n),('recall',tp/(tp+fn)),('precision',tp/(tp+fp))]:
            require(abs(float(r[key])-value)<1e-10,(file,key))
        tests.append(True)
    for cohort,model,expected in [
            ('archive','v7',(1659,593,386,101)),('archive','route_wet',(1659,595,336,99)),
            ('transfer','v7',(673,132,241,53)),('transfer','map_wet',(673,145,236,40))]:
        check('metrics',expected,cohort=cohort,model=model,subset='matched')
    for cohort,scope,model,band,expected in [
            ('archive','all','full','review',(1557,579,441,67)),('transfer','all','full','review',(647,147,209,29)),
            ('regional_test','all','full','standard',(545,93,104,42)),('regional_test','all','full','review',(545,106,130,29)),
            ('regional_test','all','temp','review',(545,120,181,15)),('regional_test','all','ph','review',(545,118,164,17)),
            ('regional_test','all','ec','review',(545,106,147,29)),('james_test','all','full','review',(1662,172,468,98)),
            ('james_test','rivanna','full','review',(118,11,28,9)),('james_test','rivanna','ph','review',(118,15,39,5))]:
        check('field_budget',expected,cohort=cohort,model='auto_'+model,scope=scope,weather='dry',band=band)
    for cohort,scope,rule,expected in [
            ('james','02080204','james',(118,18,44,2)),('virginia','all','review',(1506,296,486,111)),
            ('virginia','all','james',(1506,346,708,61)),('virginia','all','virginia',(1506,323,593,84))]:
        check('adapt_summary',expected,cohort=cohort,scope=scope,rule=rule,probe='full')
    check('lao_summary',(1305,364,175,525),subset='all',model='full_dry')
    check('history_transfer',(762,469,173,23),region='lao',policy='annual',model='earlier_rate')
    check('history_transfer',(762,445,165,47),region='lao',policy='annual',model='all_meter')
    for region,counts,target in [
            ('reserve',(1426,304,475),[146.5,163,187,189,199]),('lao',(762,492,254),[243.9,247,248]),
            ('james',(1319,0,439),[101.3,110,126,136,131]),('virginia',(931,0,310),[104,108,136,144,149])]:
        for method,exp in zip(('rate','season','combo','v8','blend'),target):
            r=row('capacity_summary',region=region,group='all',denominator=3,method=method)
            n,events,slots=numbers(r,'n events slots')
            require((n,slots)==counts[::2] and (not counts[1] or events==counts[1]),(region,method))
            caught=float(r['caught'])
            require(round(caught,1)==exp and abs(caught+float(r['false'])-slots)<1e-9 and abs(caught+float(r['missed'])-events)<1e-9,(region,method,caught))
            tests.append(True)
    coverage=row('capacity_coverage',region='reserve')
    require(numbers(coverage,'later eligible_meters matched excluded_high all_sites matched_sites')==(2104,2027,1426,190,207,142),'Virginia coverage')
    print(f'{len(tests)} headline comparisons and the Virginia inclusion counts verified')

def area_results():
    groups=('AZ','FL','IN','MN')
    def total(file,column,**filters):
        return sum(float(row('agency_'+file,agency=a,**filters)[column]) for a in groups)
    for r in rows('agency_ranking'):
        key={k:r[k] for k in ('agency','policy')}
        n,events,slots=numbers(r,'n events slots')
        counts=row('agency_coverage',**key)
        require(n==int(counts['eligible']) and slots==n//3 and
                events==int(counts['reports_high'])-int(counts['excluded_high']),(key,'Coverage'))
        for s,fp in [(r,'false'),(row('agency_within',**key,method=r['method']),'false_alerts')]:
            caught=float(s['caught'])
            require(int(s.get('visits',n))==n and int(s['events'])==events and int(s['slots'])<=slots and
                    abs(caught+float(s[fp])-int(s['slots']))<1e-8 and
                    abs(caught+float(s['missed'])-events)<1e-8,(key,r['method'],'Follow-up counts'))
    keys='later valid total_sites eligible excluded_high sites clusters'.split()
    require([total('coverage',k,policy='other') for k in keys]==[1577,1503,291,1320,135,270,85],'Agency totals')
    for policy,design,values in [('other','ranking',(439,167.25,167)),('other','within',(414,168+1/15,161)),
                                  ('returning','ranking',(298,196,192))]:
        slots=total(design,'slots',policy=policy,method='combo')
        caught=[total(design,'caught',policy=policy,method=m) for m in ('season','combo')]
        require(all(abs(x-y)<1e-8 for x,y in zip([slots,*caught],values)),(policy,design,slots,caught))
        if design=='ranking':
            test=row('agency_paired',policy=policy,agency='US_combined',left='combo',right='season')
            require(abs(100*(caught[1]-caught[0])/slots-float(test['estimate']))<1.e-9 and
                    float(test['lower'])<0<float(test['upper']),'Combined watershed estimate')
    require(total('ranking','n',policy='returning',method='profile')==897 and
            total('ranking','caught',policy='returning',method='profile')==199,'Reconstructed profiles')
    print('Four-network coverage, tied follow-ups, separate watershed limits and returning-site comparisons verified')

def sensor_results():
    for method,region,totals,catches in [
        ('device','B',(545,135,181),(94,94,90,90)),
        ('device','James',(1662,270,554),(139,149,151,157)),
        ('device','VA',(2027,488,675),(232,226,199,222)),
        ('device','networks',(1503,566,500),(185,202,180,222)),
        ('returning','VA',(1426,304,475),(165,177,180,187)),
        ('returning','networks',(897,348,298),(194,193,194,192)),
        ('returning','LAO',(762,492,254),(247,248,248,248)),
        ('other','networks',(1320,449,439),(161,159,163,167)),
        ('other','LAO',(762,492,254),(172,174,153,154))]:
        for probe,expected in zip(['temp','ph','ec','full'],catches):
            item=row('sensor_rank',region=region,method=method,probe=probe)
            require(numbers(item,'n events slots')==totals and float(item['caught'])==expected,
                    (method,region,probe,'Matched workload result'))
            if region=='networks':
                combined=sum(float(row('sensor_rank',region=k,method=method,probe=probe)['caught']) for k in ('AZ','FL','IN','MN'))
                require(combined==expected,'Regional sum')
        pair=row('sensor_paired',method=method,region=region,left='full',right='ph')
        require(abs(100*(catches[-1]-catches[1])/totals[-1]-float(pair['estimate']))<1e-9,'Full vs pH estimate')
    require(float(row('sensor_rank',region='networks',method='device',probe='control')['caught'])==209,'No-coordinate check')
    for r in rows('sensor_flags'):
        n,p,a,tp,fp,tn,fn=numbers(r,'n positives alerts tp fp tn fn')
        require(tp+fp+fn+tn==n and tp+fn==p and tp+fp==a,'Sensor confusion totals')
        if r['region'] in ('B','James') and r['probe']!='control':
            source=row('field_budget',cohort='regional_test' if r['region']=='B' else 'james_test',
                       model='auto_'+r['probe'],scope='all',weather='dry',band=r['band'])
            require(numbers(source,'n positives alerts tp fp tn fn')==(n,p,a,tp,fp,tn,fn),'Device score mismatch')
    print('Checked 36 equal-workload results, regional totals and U.S. flag comparisons')

def locked():
    from field_extension import check, members, MODES, bands, cutoff
    from research import compact
    expect(ROOT/'results/release.json',RELEASE)
    total=0
    for spec,key in [('lock','hashes'),('station/lock','hashes'),('release','hashes'),('review','sha256'),
            ('james_plan','sha256'),('compact/lock','inputs'),('adaptation','inputs'),('virginia_plan','files'),
            ('reserve_plan','inputs'),('reserve_methods','inputs'),('agency_plan','inputs'),('agency_methods','inputs')]:
        for name,h in get('results/'+spec+'.json')[key].items():
            expect(ROOT/name,h)
            total+=1
    lao=get('results/lao_protocol.json')
    require(lao['base_release']==RELEASE,'Lao protocol')
    for name,h in lao['inputs'].items():
        expect(ROOT/('research' if name.endswith('.py') else 'data')/name,h)
    hk=get('results/hk_spec.json')
    expect(ROOT/'data/hk_paired.csv',hk['source'])
    expect(ROOT/'research/hk_study.py',hk['code'])
    check()
    require(len(MODES)==18,'Expected 18 device models')
    for k in MODES:
        require(abs(1-sum(w for w,_,_ in members(k)))<1.e-8,k)
        require(0<bands()[k]<=cutoff(k)<1,k)
    for k in compact.REPORT_ONLY:
        require(len(compact.members(k))==2,k)
    print(f'{total+5} frozen input digests verified, including the extra studies. Loaded 18 device and four comparator models')

def sample():
    ids,basins,pairs=set(),set(),set()
    for name,expected in [('train',20030),('additional',20264),('archive',1681),('transfer',674),('regional_test',583),
                          ('james_test',1665),('virginia_test',1512),('reserve_test',2104),('agency_test',1577)]:
        records=list(csvrows('data/'+name+'.csv'))
        locations={r['site_id'] for r in records}
        hucs={r['huc8'] for r in records}
        dates={r['date'] for r in records}
        key={(r['site_id'],r['date']) for r in records}
        require(len(records)==len(key)==expected and not key & pairs,(name,'Overlap or repeated dates'))
        if name in ('train','additional'):
            require(max(dates)<='2024-12-17',name)
        else:
            require(min(dates)>='2025-01-01',name)
            if name!='archive':require(not ids & locations,(name,'Station overlap'))
            if name in ('transfer','regional_test'):require(not basins & hucs,(name,'Basin overlap'))
        if name=='reserve_test':
            require({r['ecoli_unit'].upper() for r in records}=={'CFU/100ML'},'Mixed reserve units')
        if name=='agency_test':
            picked=list(csvrows('data/agency_candidates.csv'))
            candidates={r['site_id'] for r in picked}
            earlier={r['site_id'] for r in csvrows('data/agency_previously_queried.csv')}
            require(len(picked)==len(candidates)==384 and not candidates & (ids|earlier),'Previously sampled agency sites')
            prior=list(csvrows('data/agency_past.csv'))
            require(len(prior)==len({(r['site_id'],r['date']) for r in prior})==6473,'Agency history')
            require(max(r['date'] for r in prior)<='2024-12-17' and max(dates)<='2026-12-11','Agency dates')
            require(all(r['site_id'] in candidates and r['ecoli_unit']=='MPN/100ML' for r in prior+records),'Agency records')
            require({r['activity'] for r in prior}.isdisjoint(r['activity'] for r in records),'Activity overlap')
            lookup={(r['site_id'],r['date']):r for r in records}
            predictions=set()
            for r in rows('agency_predictions'):
                sid=(r['site_id'],r['date'])
                require(r['training_end']<r['date'] and r['policy'] in {'other','returning'},'Leaking test date')
                if r['agency']=='LAO':continue
                q=lookup[sid]
                require(r['training_end']<='2024-12-17' and q['agency']==r['agency'] and q['huc8']==r['basin'] and
                        int(r['high'])==int(float(q['ecoli_per_100ml'])>235),'Prediction to source mismatch')
                predictions.add((sid,r['policy']))
            require(len(predictions)==1320+897,'Prediction totals')
        ids.update(locations)
        basins.update(hucs)
        pairs.update(key)
        if name=='additional':require((len(pairs),len(ids),len(basins))==(40294,1587,324),'Development counts')
    for name in ['regional_pilot','regional_history','james_past','virginia_past','reserve_past']:
        require(max(r['date'] for r in csvrows('data/'+name+'.csv'))<='2024-12-17',name)
    print(f'Checked {len(pairs):,} distinct U.S. station-days, date splits, new stations and held-out watersheds')

def sources():
    paths=set()
    for manifest in sorted((ROOT/'data').glob('*_sources.json')):
        j=get(manifest)
        label=manifest.name.split('_')[0]
        if label=='hk':
            # Original government archive is optional. Processed records are checked separately.
            if (ROOT/'research/hk/2010.csv').exists():
                for r in j:
                    file=ROOT/'research/hk'/(str(r['year'])+'.csv')
                    expect(file,r['sha256'])
                    paths.add(file)
            continue
        files=j.get('files',j.get('sources',j))
        for filename,info in files.items():
            directory={'regional':'regions','transfer':'raw'}.get(label,label)
            if filename=='51_station.zip' and label in ['james','virginia','reserve']:directory='raw'
            file=ROOT/'research'/directory/filename
            expect(file,info['sha256'])
            paths.add(file)
    for station,info in get('data/lao_estimates.json').items():
        file=ROOT/'research/power'/(station+'.json')
        expect(file,info['sha256'])
        paths.add(file)
    print(f'{len(paths)} available source files match their recorded hashes')

def generated():
    from prototype import app
    from regional import build
    from docs import notes
    from pilot import build as pilot
    require(pilot.render()==(ROOT/"Pilot.html").read_text(encoding="utf8"),"Stale pilot log")
    require(app.render()==app.TARGET.read_text(encoding='utf8'),'Stale browser demo')
    require(build.render()==(ROOT/'Regional.html').read_text(encoding='utf8'),'Stale regional comparison')
    require(build.example()==(ROOT/'regional/example_laos.csv').read_text(encoding='utf8'),'Stale Lao example')
    for tag in ['Model','Sources']:
        require(notes.render(tag)==(ROOT/(tag+'.html')).read_text(encoding='utf8'),tag)
    print('Demo, regional comparison, pilot log, model notes and credits match their inputs')

if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Run without -O to enable checks in the study code.')
    distribution()
    pages()
    firmware()
    metrics()
    area_results()
    sensor_results()
    if '--field' not in sys.argv and (ROOT/'field_extension.py').is_file():
        locked()
        sample()
        sources()
        generated()
    print('Offline checks passed. Physical hardware and prospective performance remain untested.')
