// Identical feature slots, float32 tree splits and model weights as ConradField/Model.h.
function fieldModel(payload){
  'use strict';
  const raw=Uint8Array.from(atob(payload.forest),v=>v.charCodeAt(0));
  const data=new DataView(raw.buffer),{parts,heads,sites}=payload;
  const byCode=new Map(sites.map(v=>[v[0],v])),byID=new Map(sites.map(v=>[v[1],v]));
  const f=Math.fround,finite=Number.isFinite,log=Math.log1p;
  const numeric=v=>finite(v)?v:NaN;
  function cdf(z){
    if(z>8.3)return 1;
    if(z< -8.3)return 0;
    let term=z,sum=z;
    for(let n=3;n<=385;n+=2){
      term*=z*z/n;
      if(sum+term===sum)break;
      sum+=term;
    }
    return Math.max(0,Math.min(1,.5+sum*Math.exp(-.5*z*z)/Math.sqrt(2*Math.PI)));
  }
  function dateParts(t){
    if(!Array.isArray(t)||t.length!==6||!t.every(Number.isInteger))return null;
    const [y,m,d,h,n,s]=t, dt=Date.UTC(y,m-1,d);
    if(y<2025||y>2099||m<1||m>12||d<1||new Date(dt).getUTCDate()!==d||h<0||h>=24||n<0||n>=60||s<0||s>=60)return null;
    return [(dt-Date.UTC(y,0,1))/86400000+1,(3600*h+60*n+s)/3600];
  }
  const rainOK=r=>Array.isArray(r)&&r.length===4&&r.every((v,i)=>finite(v)&&v>=0&&v<=5000&&(!i||v>=r[i-1]));
  function features(a,station){
    const x=new Float32Array(36).fill(NaN);
    const date=dateParts(a.time);
    if(!date)return x;
    const phase=date[0]*2*Math.PI/365.25,ec=log(numeric(a.ec));
    x.set([numeric(a.temp),numeric(a.ph),ec,Math.sin(phase),Math.cos(phase),date[1]]);
    if(rainOK(a.rain)){
      const [r,b,c,s]=a.rain;
      x.set([r,b,c,s,b-r,c-b,s-c,.48*r+.27*b+.18*c+.07*s].map(log),6);
    }
    x[14]=numeric(a.lat);x[15]=numeric(a.lon);
    const site=station&&byCode.get(a.code);
    if(site){
      const h=site[2],m=site[3][a.time[1]-1];
      x[14]=h[0];x[15]=h[1];x.set(h.slice(2),17);
      x.set([ec-h[5],numeric(a.ph)-h[6],numeric(a.temp)-h[7]],25);
      x.set(m,28);x.set([ec-m[2],numeric(a.ph)-m[3],numeric(a.temp)-m[4]],33);
    }
    return x;
  }
  function infer(i,x){
    if(!Number.isInteger(i)||i<0||i>=heads.length)return NaN;
    const k=i>>1,meters=k>=6?k-6:k;
    if(!finite(x[0])||!finite(x[3])||!finite(x[4])||!finite(x[5]))return NaN;
    if(meters!==0&&meters!==2&&!finite(x[1])||meters>=2&&!finite(x[2]))return NaN;
    if(i%2)for(let j=6;j<14;j++)if(!finite(x[j]))return NaN;
    if(k>=4&&(!finite(x[14])||!finite(x[15])))return NaN;
    if(k>=5)for(let j=17;j<36;j++){
      if((j===25||j===33)&&meters<2)continue;
      if((j===26||j===34)&&(meters===0||meters===2))continue;
      if(!finite(x[j]))return NaN;
    }
    const [start,end]=heads[i];
    let score=0;
    for(let b=start;b<end;b++){
      const [offset,nTrees,base,weight,cls]=parts[b];
      let p=offset,total=base;
      for(let t=0;t<nTrees;t++){
        const count=raw[p++];
        let node=p;
        for(let level=0;;level++){
          if(level>7||node>=p+6*count)return NaN;
          const v=data.getFloat32(node,true),feature=raw[node+4];
          if(feature===255){total=f(total+v);break}
          if(!finite(x[feature]))return NaN;
          node=p+6*(raw[node+5]+(x[feature]<v?0:1));
        }
        p+=6*count;
      }
      score+=weight*(cls?f(1/f(1+f(Math.exp(-total)))):cdf((total-Math.log10(236))*2));
    }
    return score;
  }
  function every(a){
    const plain=features(a,false),historic=features(a,true);
    return heads.map((_,i)=>infer(i,i>=10?historic:plain));
  }
  function classify(a){
    const fail=why=>({label:'Readings only',reason:why});
    if(!['us','map','station'].includes(a.place))return fail('Readings-only mode is active. Keep measurements for local validation.');
    const mode=['temp','ph','ec','full','pair'].indexOf(a.probe);
    if(mode<0)return fail('Select the sensor configuration.');
    if(!dateParts(a.time))return fail('Enter a local date and time from 2025 to 2099.');
    if(!finite(a.temp)||a.temp<0||a.temp>45)return fail('Water temperature must be 0 to 45 °C.');
    if(mode!==0&&mode!==2&&(!finite(a.ph)||a.ph<2||a.ph>12))return fail('pH must be 2 to 12.');
    if(mode>=2&&(!finite(a.ec)||a.ec<1||a.ec>=2000))return fail('K=1 requires 1 to less than 2,000 µS/cm at 25 °C.');
    if(a.place==='station'&&!byCode.has(a.code))return fail('Select the exact station or choose a different U.S. setting.');
    if(a.place==='map'&&(!finite(a.lat)||a.lat<24||a.lat>50||!finite(a.lon)||a.lon< -125||a.lon> -66))
      return fail('Enter a confirmed U.S. freshwater location from 24–50° N and 66–125° W.');
    if(a.rain!=null&&!rainOK(a.rain))return fail('Supply four nondecreasing prior totals between 0 and 5,000 mm or turn off rain data.');
    const group=mode<3?(a.place==='station'?mode+6:mode):a.place==='station'?5:a.place==='map'?4:3;
    const i=group*2+(a.rain!=null?1:0);
    const score=infer(i,features(a,group>=5));
    if(!finite(score))return fail('Check readings. Required information is missing.');
    const [,,threshold,review,name]=heads[i];
    const label=score>=threshold?'Flagged':score>=review?'Review band':'Below cutoff';
    return {score,threshold,review,name,index:i,label};
  }
  function inspect(a){
    const d=classify(a);
    if(a.probe!=='full'||d.reason)return d;
    if(a.temp<.5||a.temp>44.5||a.ph<2.15||a.ph>11.85||a.ec<21||a.ec>=1980)return {...d,check:'near limit'};
    let changes=0;
    for(let j=0;j<8;j++){
      const p=classify({...a,temp:a.temp+(j&1?.5:-.5),ph:a.ph+(j&2?.15:-.15),ec:a.ec+(j&4?20:-20)});
      if(p.reason)return {...d,check:'near limit'};
      changes+=Number(p.label!==d.label);
    }
    return {...d,changes,check:changes?'recheck':'same at corners'};
  }
  return {every,inspect,classify,byID,byCode,heads,build:payload.id};
}
if(typeof module!=='undefined')module.exports=fieldModel;
