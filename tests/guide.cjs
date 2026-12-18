const {chromium}=require('playwright-core'),assert=require('node:assert/strict');
const path=require('path'),{pathToFileURL}=require('url');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true});
 try{
  const p=await browser.newPage({offline:true,viewport:{width:1220,height:945}});
  p.setDefaultTimeout(5000);
  const errors=[];
  p.on('pageerror',e=>errors.push(e.message));p.on('request',r=>{if(/^https?:/.test(r.url()))errors.push(r.url())});
  await p.goto(pathToFileURL(path.join(__dirname,'../Guide.html')).href);
  assert(await p.evaluate(()=>[...document.querySelectorAll('a[href^="#"]')].every(a=>document.querySelector(a.hash))));
  assert.deepEqual(await p.evaluate(()=>[...document.querySelectorAll('a[href^="https://"]')].map(a=>a.hostname).sort()),['docs.waveshare.net','save.0531yun.com']);
  assert.equal(await p.locator('.check input').count(),6);
  assert.equal(await p.textContent('#status'),'0 of 6 checks');
  await p.check('#hardwareOK');await p.check('#probeOK');await p.check('#logOK');
  assert.equal(await p.textContent('#status'),'3 of 6 checks');
  await p.reload();
  assert.equal(await p.textContent('#status'),'3 of 6 checks');
  assert(await p.isChecked('#hardwareOK'));
  assert(await p.evaluate(()=>[...document.images].length===7&&[...document.images].every(x=>x.naturalWidth===800&&x.naturalHeight===480)));
  for(let i=0;i<await p.locator('summary').count();i++)await p.locator('summary').nth(i).click();
  for(const width of [1220,910,820,425,360,320]){
    await p.setViewportSize({width,height:905});
    await p.evaluate(()=>new Promise(resolve=>{
      window.scrollTo(0,0);
      requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(true)));
    }));
    assert.equal(await p.locator('nav').count(),1);
    assert(await p.evaluate(()=>!!document.elementFromPoint(innerWidth*.55,innerHeight-20).closest('main')));
    const overflow=await p.evaluate(()=>[...document.querySelectorAll('body,table,section,pre,aside,header,footer,div.grid')].filter(n=>n.scrollWidth>n.clientWidth+1).map(n=>[n.tagName,n.id,n.scrollWidth,n.clientWidth]));
    if(process.env.RENDER&&[1220,360].includes(width))await p.screenshot({path:path.join(process.env.RENDER,'guide'+width+'.png')});
    assert.deepEqual(overflow,[],width+'px '+JSON.stringify(overflow));
  }
  assert.deepEqual(errors,[]);
  console.log('Guide OK (6 widths, 7 actual UI images, checklist persistence, no external requests)');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
