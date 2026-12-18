// This page contains all four images. It cannot connect or write without two separate clicks.
const $=id=>document.getElementById(id);
const payload=JSON.parse($('payload').textContent);
let api=null,images=null,link=null,checked=false,busy=false,downloadURL=null;
function status(s,err=false){
  $('status').textContent=s;$('status').dataset.error=String(err);
}
function log(t){
  if(!/MAC:/i.test(t))$('events').textContent=($('events').textContent+t).slice(-1400);
  $('events').scrollTop=$('events').scrollHeight;
}
function refresh(){
  const attached=!!link,serial=!!navigator.serial&&window.isSecureContext;
  $('connect').disabled=busy||attached||!api||!images||!serial||!['28141','27848'].includes($('board').value);
  $('board').disabled=busy||attached;
  $('disconnect').hidden=!attached;$('disconnect').disabled=busy;
  $('logsTab').disabled=busy||attached;$('installTab').disabled=busy;
  $('confirm').disabled=busy||!checked;$('step2').hidden=!checked;
  $('flash').disabled=busy||!attached||!checked||!$('confirm').checked;
  $('test').disabled=$('export').disabled=busy||attached||!serial;
}
function tab(install){
  $('installTab').setAttribute('aria-pressed',String(install));
  $('logsTab').setAttribute('aria-pressed',String(!install));
  $('installView').hidden=!install;$('logsView').hidden=install;
  $('events').textContent='';$('progress').value=0;
  status(!navigator.serial||!window.isSecureContext?'Use desktop Chrome or Edge on a local file or HTTPS page.':
    install?(images&&api?'Files checked. Select the exact board model.':'Installer unavailable. Reopen an intact copy.'):'Connect by USB, wait for Live, then choose a command.');
  refresh();
}
function explain(e){
  status(e.name==='NotFoundError'?'No port selected.':(e.message||String(e)).slice(0,320),true);
}
async function closeLink(){
  checked=false;$('confirm').checked=false;
  if(link)try{await link.transport.disconnect()}catch{log('\nPort closed or disconnected.')}
  link=null;
}
async function connect(){
  if($('connect').disabled)return;
  busy=true;refresh();$('events').textContent='';$('progress').value=0;
  try{
    const port=await navigator.serial.requestPort();
    status('Checking the chip and flash size…');
    const transport=new api.Transport(port,false);
    link={port,transport};
    const loader=new api.ESPLoader({transport,baudrate:115200,romBaudrate:115200,
      terminal:{clean(){},write:log,writeLine:t=>log(t+'\n')}});
    link.loader=loader;
    await loader.main();
    if(loader.chip?.CHIP_NAME!=='ESP32-S3')throw Error('Stopped. This board does not report an ESP32-S3.');
    if(loader.secureDownloadMode)throw Error('Stopped. This board is locked.');
    const security=await loader.getSecurityInfo();
    if(security.flashCryptCnt!==0||security.parsedFlags?.SECURE_BOOT_EN!==false||
       security.parsedFlags?.SECURE_DOWNLOAD_ENABLE!==false)
      throw Error('Stopped. Use a dedicated, unprotected development board.');
    if(await loader.detectFlashSize()!=='16MB')throw Error('Stopped. Could not confirm 16 MB of flash.');
    checked=true;status('ESP32-S3 and 16 MB confirmed. Verify the board label and 8 MB OPI PSRAM before installing.');
  }catch(e){await closeLink();explain(e)}
  finally{busy=false;refresh()}
}
async function write(){
  if($('flash').disabled||!checked||!link||!$('confirm').checked)return;
  busy=true;refresh();
  const {loader}=link;
  try{
    let checks=0;
    status('Writing firmware. Keep USB connected until verification finishes.');
    const totalSize=images.reduce((n,it)=>n+it.data.length,0);
    await loader.writeFlash({
      fileArray:images.map(i=>({address:i.address,data:i.data.slice()})),
      flashMode:'keep',flashSize:'keep',flashFreq:'keep',eraseAll:false,compress:true,
      reportProgress(i,done,total){
        const prev=images.slice(0,i).reduce((n,it)=>n+it.data.length,0);
        $('progress').value=Math.min(99,100*(prev+images[i].data.length*done/Math.max(1,total))/totalSize);
      },
      // esptool-js compares this value with the chip's digest after writing each image.
      calculateMD5Hash(bytes){
        const f=images[checks++];
        if(!f||f.data.length!==bytes.length||!bytes.every((v,i)=>v===f.data[i]))
          throw Error('Image changed. Stop and reopen a fresh package.');
        return f.md5;
      }
    });
    if(checks!==4)throw Error('Incomplete flash verification. Reconnect in bootloader mode.');
    $('progress').value=100;
    try{await loader.after('hard_reset')}catch{log('\nManual reset may be needed.')}
    status('All four images verified. Press RESET if needed. Wait for Live, then open Export readings and run the replay check.');
  }catch(e){explain(e)}
  finally{await closeLink();busy=false;refresh()}
}
function offerLog(body){
  const lines=body.trim().split('\n');
  // The device uses a restricted 21-column vocabulary. Reject partial and spreadsheet formula input.
  if(lines[0]!==payload.header||lines.length>33)throw Error('This is not a complete V8 log.');
  let last=0;
  for(const s of lines.slice(1)){
    const f=s.split(',');
    if(f.length!==21||s.length>=360||!/^[0-9]+$/.test(f[0])||Number(f[0])<=last||
       !/^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d$/.test(f[1])||!/^[0-9a-f]{12}$/.test(f[20])||
       f.some(v=>!/^([a-zA-Z0-9][a-zA-Z0-9 _:./+=-]*|-\d+(\.\d+)?)?$/.test(v)))
      throw Error('Unexpected CSV record. Check the firmware version or retry.');
    last=Number(f[0]);
  }
  const n=lines.length-1;
  if(n){
    downloadURL=URL.createObjectURL(new Blob([lines.join('\r\n')+'\r\n'],{type:'text/csv;charset=utf-8'}));
    $('download').href=downloadURL;
    $('download').download='Conrad-'+lines[1].slice(lines[1].indexOf(',')+1,lines[1].indexOf(',')+11)+'-'+last+'.csv';
    $('download').hidden=false;
  }
  status(n?n+' saved reading'+(n===1?'':'s')+'. Use Save CSV to keep a local copy.':'Connected. No saved readings yet.');
}
async function command(cmd){
  if(busy||link)return;
  busy=true;refresh();$('events').textContent='';$('progress').value=0;
  let port,reader,timer,expired=false;
  if(cmd==='EXPORT'){
    if(downloadURL)URL.revokeObjectURL(downloadURL);
    downloadURL=null;$('download').hidden=true;$('download').removeAttribute('href');
  }
  try{
    port=await navigator.serial.requestPort();
    await port.open({baudRate:115200});
    status('Waiting for the Conrad board…');
    reader=port.readable.getReader();
    const writer=port.writable.getWriter();
    try{await writer.write(new TextEncoder().encode(cmd+'\n'))}finally{writer.releaseLock()}
    const decoder=new TextDecoder('utf-8',{fatal:true});
    timer=setTimeout(()=>{expired=true;reader.cancel().catch(()=>{})},9000);
    let reply='';
    for(;;){
      const {value,done}=await reader.read();
      if(done||expired)throw Error('No complete reply. Check the USB port, wait for Live and try again.');
      reply+=decoder.decode(value,{stream:true});
      if(reply.length>24576)throw Error('Unexpected response. Check the selected port.');
      if(cmd==='TEST'){
        const result=reply.match(/(?:^|\n)Replay self-test (\d+)\/(\d+)\r?\n/);
        if(!result)continue;
        if(result[1]!=='10'||result[2]!=='10')throw Error('Replay check failed. '+result[1]+'/'+result[2]+' matched. Do not use this build.');
        status('10/10 replay scores matched. The sensor, screen and clock still need separate checks.');break;
      }
      const m=reply.replace(/\r/g,'').match(/(?:^|\n)BEGIN_CONRAD_CSV\n([\s\S]*?)\nEND_CONRAD_CSV\n/);
      if(m){offerLog(m[1]);break}
    }
    $('progress').value=100;
  }catch(e){explain(e)}
  finally{
    clearTimeout(timer);
    if(reader){try{await reader.cancel()}catch{} reader.releaseLock()}
    if(port)try{await port.close()}catch{}
    busy=false;refresh();
  }
}
$('installTab').onclick=()=>tab(true);$('logsTab').onclick=()=>tab(false);
$('board').onchange=$('confirm').onchange=refresh;
$('connect').onclick=connect;$('flash').onclick=write;
$('disconnect').onclick=async()=>{busy=true;refresh();await closeLink();busy=false;tab(true)};
$('export').onclick=()=>command('EXPORT');$('test').onclick=()=>command('TEST');
navigator.serial?.addEventListener('disconnect',async e=>{
  if(link&&link.port===e.target&&!busy){busy=true;refresh();await closeLink();status('Disconnected. Reconnect before installing.',true);busy=false;refresh()}
});
window.addEventListener('beforeunload',e=>{if(busy){e.preventDefault();e.returnValue=''}});
async function initialize(){
  try{
    if(!window.isSecureContext||!navigator.serial||!crypto.subtle)throw Error('Use desktop Chrome or Edge with Web Serial enabled. Open this file locally or on HTTPS.');
    api=await driver();
    if(!api.ESPLoader||!api.Transport||payload.images.length!==4)throw Error('Installer is incomplete.');
    const stops=[32768,36864,65536,3211264];
    images=await Promise.all(payload.images.map(async(f,i)=>{
      const data=Uint8Array.from(atob(f.data),v=>v.charCodeAt(0));
      const sha=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',data)),v=>v.toString(16).padStart(2,'0')).join('');
      if(sha!==f.sha256||data.length!==f.bytes||f.address!==[0,32768,57344,65536][i]||
         f.address+data.length>stops[i]||!data.length||data.length%4||!/^[a-f0-9]{32}$/.test(f.md5))
        throw Error('Firmware integrity check failed. Use an intact copy of the installer.');
      return {...f,data};
    }));
    tab(true);
  }catch(e){explain(e);refresh()}
}
initialize();
