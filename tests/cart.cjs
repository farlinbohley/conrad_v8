const {chromium}=require('playwright-core'),path=require('path'),{pathToFileURL}=require('url'),assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true});
 try{for(const w of [320,360,960]){
  const page=await browser.newPage({offline:true,viewport:{width:w,height:820}}),errors=[];
  page.on('pageerror',err=>errors.push(String(err)));
  await page.goto(pathToFileURL(path.join(__dirname,'../Taobao.html')).href);
  assert.equal(await page.textContent('#total'),'¥991 – 1,191');
  assert.equal(await page.locator('a[href^="https://s.taobao.com/"]').count(),14);
  await page.locator('#compare summary').click();
  const values=()=>page.locator('#kitStats tr').evaluateAll(rows=>rows.map(tr=>Array.from(tr.cells).slice(1).map(v=>Number(v.innerText.replaceAll(',','')))));
  assert.deepEqual(await values(),[[90,45,91,181],[94,41,87,181],[90,45,91,181],[94,41,87,181]]);
  await page.selectOption('#costRule','review');
  assert.deepEqual(await values(),[[106,29,130,236],[118,17,164,282],[106,29,147,253],[120,15,181,301]]);
  await page.selectOption('#sample','device_networks');await page.selectOption('#costRule','limit');
  assert.deepEqual((await values()).map(v=>v[0]),[222,202,180,185]);
  assert.match(await page.innerText('#explainPrice'),/209 in 500/);
  await page.evaluate(()=>document.querySelector('#compare').scrollIntoView());
  if(process.env.RENDER)await page.screenshot({path:path.join(process.env.RENDER,'shopping-'+w+'.png')});
  await page.selectOption('#sample','returning_LAO');
  assert(await page.isDisabled('#costRule'));
  assert.deepEqual((await values()).map(v=>v[0]),[248,248,248,247]);
  const options=await page.locator('#sample option').evaluateAll(a=>a.map(x=>x.value));
  assert.equal(options.length,13);
  for(const sample of options){
    await page.selectOption('#sample',sample);
    assert.equal(await page.isDisabled('#costRule'),!sample.startsWith('device_'));
    for(const choice of sample.startsWith('device_')?['limit','standard','review']:['limit']){
      if(!await page.isDisabled('#costRule'))await page.selectOption('#costRule',choice);
      const rows=await values();
      assert.equal(rows.length,4);
      for(const [caught,missed,wrong,total] of rows){
        assert.equal(caught+missed,rows[0][0]+rows[0][1]);
        assert.equal(caught+wrong,total);
        if(choice==='limit')assert.equal(total,rows[0][3]);
      }
      assert(!/NaN|undefined/.test(await page.innerText('#compare')));
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth),sample+' '+w);
    }
  }
  await page.locator('#compare summary').click();
  await page.locator('main summary').first().click();
  await page.evaluate(()=>window.scrollTo(0,0));
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth));
  if(process.env.RENDER) await page.screenshot({path:path.join(process.env.RENDER,'cart'+w+'.png')});
  for(const [j,value] of [580,241.35,109,60,0].entries())await page.fill('#q'+j,String(value));
  await page.check('#got1');await page.reload();assert.equal(await page.textContent('#total'),'¥990.35');assert(await page.isChecked('#got1'));
  await page.selectOption('#build','1');assert.equal(await page.textContent('#total'),'¥721 – 921');
  assert.match(await page.textContent('tr.active'),/pH \+ temp/);
  assert.match(await page.textContent('#sensor'),/RS-PH-N01-3/);assert.equal(await page.inputValue('#q0'),'');
  await page.selectOption('#build','2');assert.equal(await page.textContent('#total'),'¥731 – 931');
  await page.selectOption('#build','3');assert.match(await page.textContent('#total'),/\+ probe/);
  await page.selectOption('#build','0');assert.equal(await page.textContent('#total'),'¥990.35');
  await page.goto(pathToFileURL(path.join(__dirname,'../Taobao.html')).href+'#compare');
  assert(await page.isVisible('#kitStats'));
  assert.deepEqual(errors,[]);await page.close();
  console.log(w,'OK');
 }}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
