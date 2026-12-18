const fs=require('fs'),path=require('path'),os=require('os'),assert=require('node:assert/strict');
const {chromium}=require('playwright-core'),{pathToFileURL}=require('url');
const html=fs.readFileSync(path.join(__dirname,'../USB_CN.html'),'utf8');
// Create only a disposable test page. The real installer has no test mode.
function stub(){
  window.s={chip:'ESP32-S3',size:'16MB',secure:false,boot:false,closes:0,checks:0,starts:0,calls:[],commands:[],reply:''};
  class Transport{constructor(p){this.p=p}async disconnect(){s.closes++}}
  class ESPLoader{
    constructor({transport}){this.transport=transport}
    async main(){s.starts++;this.chip={CHIP_NAME:s.chip};this.secureDownloadMode=s.secure}
    async getSecurityInfo(){return {flashCryptCnt:0,parsedFlags:{SECURE_BOOT_EN:s.boot,SECURE_DOWNLOAD_ENABLE:s.secure}}}
    async detectFlashSize(){return s.size}
    async writeFlash(o){
      s.calls.push([o.eraseAll,o.flashSize,o.flashMode,o.flashFreq,o.compress,o.fileArray.map(f=>f.address)]);
      o.fileArray.forEach((f,i)=>{
        if(s.change&&i===0)f.data[0]^=1;
        const md5=o.calculateMD5Hash(f.data);
        if(md5.length!==32)throw Error('Fail MD5');
        s.checks++;o.reportProgress(i,f.data.length,f.data.length);
      });
    }
    async after(mode){s.reset=mode}
  }
  window.fakeAPI={Transport,ESPLoader};
  const serial=new EventTarget();
  serial.requestPort=async()=>({
    async open({baudRate}){s.speed=baudRate},async close(){s.closes++},
    get writable(){return new WritableStream({write(bytes){s.commands.push(new TextDecoder().decode(bytes))}})},
    get readable(){return new ReadableStream({start(controller){
      for(let j=0;j<s.reply.length;j+=7)controller.enqueue(new TextEncoder().encode(s.reply.slice(j,j+7)));controller.close();
    }})}
  });
  Object.defineProperty(navigator,'serial',{value:serial});
}
(async()=>{
 const scratch=fs.mkdtempSync(path.join(os.tmpdir(),'field-usb-'));
 const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true});
 try{
  for(const mode of ['intact','corrupt','simulated']){
   const page=await browser.newPage({offline:true,viewport:{width:mode==='intact'?360:940,height:960}});
   const errors=[],web=[];
   page.setDefaultTimeout(5500);
   page.on('pageerror',e=>errors.push(e.message.slice(0,120)));
   page.on('request',r=>{if(r.url().startsWith('http'))web.push(r.url())});
   await page.addInitScript(stub);
   let file=path.join(__dirname,'../USB_CN.html');
   if(mode!=='intact'){
     file=path.join(scratch,mode+'.html');
     fs.writeFileSync(file,mode==='corrupt'?html.replace(/"sha256":"[^"]+"/,'"sha256":"X"'):
        html.replace(/const driver=\(\)=>import\([^\n]+;/,'const driver=async()=>window.fakeAPI;'));
   }
   await page.goto(pathToFileURL(file).href);
   await page.waitForFunction(()=>!document.getElementById('status').textContent.startsWith('正在检查内置'));
   const status=()=>page.textContent('#status');
   if(mode==='corrupt'){assert.match(await status(),/完整性检查失败/);assert(await page.isDisabled('#connect'))}
   else{
    assert.match(await status(),/检查通过/);
    assert(await page.isDisabled('#connect'));assert(await page.isDisabled('#flash'));
    await page.selectOption('#board','28141');assert(await page.isEnabled('#connect'));
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth));
    if(process.env.RENDER)await page.screenshot({path:path.join(process.env.RENDER,'usb-'+mode+'.png')});
   }
   if(mode==='intact'){
     assert.deepEqual(await page.evaluate(()=>[...document.querySelectorAll('a[href^="https://"]')].map(a=>a.hostname).sort()),['docs.waveshare.net','save.0531yun.com']);
     await page.selectOption('#board','27848');assert(await page.isEnabled('#connect'));
     await page.selectOption('#board','28141');
     for(const width of [320,375,430,720,1000,1280]){
       await page.setViewportSize({width,height:950});
       const elements=await page.evaluate(()=>[document.documentElement.scrollWidth,innerWidth,Array.from(document.images).every(i=>i.naturalWidth>0),document.querySelectorAll('a[href^="#"]').length]);
       assert(elements[0]<=elements[1]&&elements[2]&&elements[3]>=3,JSON.stringify(elements));
       assert(await page.evaluate(()=>[...document.querySelectorAll('a[href^="#"]')].every(a=>document.querySelector(a.hash))));
       if(process.env.RENDER&&[375,1000].includes(width)){
         await page.screenshot({path:path.join(process.env.RENDER,'first-'+width+'.png')});
         await page.click('#logsTab');
         await page.screenshot({path:path.join(process.env.RENDER,'logs-'+width+'.png')});
         await page.click('#installTab');
         if(width===1000)await page.locator('#diagram svg').screenshot({path:path.join(process.env.RENDER,'wiring.png')});
         await page.evaluate(()=>window.scrollTo(0,0));
       }
     }
     assert.equal(await page.evaluate(()=>s.calls.length),0);
   }
   if(mode==='simulated'){
    for(const [obj,re] of [[{chip:'ESP8266'},/ESP32-S3/],[{chip:'ESP32-S3',size:'8MB'},/16 MB/],[{size:'16MB',secure:true},/已锁定/],[{secure:false,boot:true},/安全配置/]]){
      await page.evaluate(v=>Object.assign(s,v),obj);
      await page.click('#connect');assert.match(await status(),re);
      assert(await page.isDisabled('#flash'));assert.equal(await page.evaluate(()=>s.calls.length),0);
    }
    await page.evaluate(()=>{s.boot=false;s.change=true});await page.click('#connect');
    assert(await page.isDisabled('#flash'));await page.check('#confirm');await page.click('#flash');
    assert.match(await status(),/固件内容发生变化/);
    await page.evaluate(()=>{s.change=false});await page.click('#connect');assert(await page.isDisabled('#flash'));
    if(process.env.RENDER)await page.screenshot({path:path.join(process.env.RENDER,'before-write.png')});
    await page.check('#confirm');await page.click('#flash');assert.match(await status(),/写入成功，4 个固件文件均已校验/);
    const state=await page.evaluate(()=>s);
    assert.equal(state.checks,4);assert.equal(state.reset,'hard_reset');
    assert.deepEqual(state.calls[1],[false,'keep','keep','keep',true,[0,32768,57344,65536]]);
    await page.click('#logsTab');
    const reply=async (text,cmd='#export')=>{await page.evaluate(v=>s.reply=v,text);await page.click(cmd);await page.waitForFunction(()=>!document.getElementById('test').disabled);return status()};
    assert.match(await reply('noise\nReplay self-test 10/10\r\n','#test'),/10\/10 模型自检通过/);
    assert.match(await reply('Replay self-test 9/10\r\n','#test'),/自检未通过/);
    const data=JSON.parse(html.match(/<script id="payload" type="application\/json">(.+)<\/script>/)[1]);
    const row='42,2026-06-16 09:42:00,Combo K=1,US / coordinates,,37.00000,-77.00000,22.6,7.20,336.0,,,,,map_dry,0.31,0.261,0.220,Flagged,recheck,'+data.build;
    const body=r=>'hello\r\nBEGIN_CONRAD_CSV\r\n'+data.header+'\r\n'+r+'END_CONRAD_CSV\r\n';
    assert.match(await reply(body('')),/尚无已保存/);
    assert.match(await reply(body(row+'\r\n')),/读取到 1 条/);
    const dl=page.waitForEvent('download');await page.click('#download');const d=await dl;
    assert.equal(fs.readFileSync(await d.path(),'utf8'),data.header+'\r\n'+row+'\r\n');
    assert.match(await reply(body(row.replace('Combo K=1','=BAD')+'\r\n')),/记录格式有误/);
    assert(await page.isHidden('#download'));
    assert.match(await reply('partial'),/没有收到完整回复/);
    assert.deepEqual(await page.evaluate(()=>s.commands),['TEST\n','TEST\n','EXPORT\n','EXPORT\n','EXPORT\n','EXPORT\n']);
   }
   assert.deepEqual(errors,[]);assert.deepEqual(web,[]);await page.close();console.log('USB '+mode+' OK');
  }
 }finally{await browser.close();fs.rmSync(scratch,{recursive:true,force:true})}
})().catch(e=>{console.error(e);process.exitCode=1});
