'use strict';
const assert=require('node:assert/strict'),path=require('node:path'),fs=require('node:fs');
const {chromium}=require('playwright-core'),{pathToFileURL}=require('node:url');
const target=path.resolve(__dirname,'../Pilot.html');
const example=JSON.parse(fs.readFileSync(target,'utf8').split('id="example">')[1].split('</script>')[0]);
const file=(v,i)=>({name:'data-'+i+'.csv',mimeType:'text/csv',buffer:Buffer.from(v)});
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true});
  try{
    for(const width of [1220,820,375,320]){
      const page=await browser.newPage({offline:true,viewport:{width,height:895}});
      const errors=[],read=id=>page.innerText('#'+id),click=id=>page.click('#'+id);
      const fit=async()=>assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),width+' overflow');
      const shot=async key=>{if(process.env.RENDER&&[1220,375].includes(width))await page.screenshot({path:path.join(process.env.RENDER,'pilot-'+width+key+'.png')})};
      const download=async id=>{const done=page.waitForEvent('download');await click(id);return fs.readFileSync(await (await done).path(),'utf8')};
      page.setDefaultTimeout(5000);
      page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{if(/^https?:/.test(r.url()))errors.push(r.url())});
      await page.goto(pathToFileURL(target).href);
      await fit();await shot('start');
      await click('plan');assert.match(await read('planNote'),/start date/);
      await page.fill('#start','2027-03-02');assert.equal((await download('plan')).trim().split('\n').length,73);
      await page.locator('summary').click();await fit();
      await click('sample');
      assert.equal(await read('matched'),'118 / 118');assert.equal(await read('overlap'),'8');
      assert.equal(await page.locator('#tagRows tr').count(),11);assert.match(await read('usRows'),/55.0%/);
      assert.match(await read('source'),/simulated/i);assert(await page.isHidden('#issues'));
      await fit();await shot('data');
      const paired=await download('paired');
      assert.equal(paired.trim().split('\n').length,119);
      await page.setInputFiles('#ledger',file(example.schedule,0));assert(await page.isHidden('#output'));
      await page.setInputFiles('#backups',example.backups.map(file));await click('run');
      await page.waitForSelector('#matched');assert.equal(await read('matched'),'118 / 118');assert(await page.isHidden('#us'));
      assert(!(await download('summary')).includes('US retrospective'));
      await page.selectOption('#region','us');await click('run');assert.match(await read('feedback'),/Verify/);
      await page.check('#accepted');await click('run');await page.waitForSelector('#usRows');
      assert.match(await read('usRows'),/55.0%/);await fit();
      await page.setInputFiles('#backups',example.backups.slice(0,2).map(file));assert(!(await page.isChecked('#accepted')));
      await page.selectOption('#region','log');await click('run');await page.waitForSelector('#output');
      assert.equal(await read('matched'),'60 / 118');assert.equal((await download('issues')).trim().split('\n').length,59);
      await page.setInputFiles('#backups',file('broken',0));await click('run');
      await page.waitForFunction(()=>document.getElementById('feedback').dataset.error==='true');
      assert(await page.isHidden('#output'));await click('clear');assert.equal(await page.inputValue('#ledger'),'');
      await fit();assert.deepEqual(errors,[]);console.log('Pilot '+width+' OK');await page.close();
    }
  }finally{await browser.close()}
})().catch(e=>{console.error(String(e.stack||e).slice(0,430));process.exitCode=1});
