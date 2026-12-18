#include "mock_hal.h"
#include "ConradField.ino"
using Bytes=std::vector<uint8_t>;
static int total=0,configReads=0,dataReads=0;
static bool failCRC=false,noData=false,badK=false,manual=false,badTemp=false,badCoeff=false;
static Bytes simulate(Bytes q){
  total++;
  assert(q.size()==8&&crc16(q.data(),q.size())==0&&q[1]==3);
  assert(q[2]==0&&q[4]==0);
  const uint8_t id=q[0],reg=q[3],n=q[5];
  if(noData)return {};
  Bytes out={id,3,uint8_t(2*n)};
  auto word=[&](uint16_t x){out.push_back(x>>8);out.push_back(x&255);};
  if(reg==0x60){assert(n==1&&id==1);word(manual);configReads++;}
  else if(reg==0x56||reg==0x52){
    assert(n==4&&(id==1||id==2));
    word(badCoeff?0x3cf5:0x3ca3);word(0xd70a);
    word(badK?0x4120:0x3f80);word(0x0000);configReads++;
  }else {
    assert(!reg);dataReads++;
    if(n==5){assert(id==1);word(675);word(4456);word(255);word(223);word(245);}
    else {assert(n==2);word(id==2?4456:675);word(badTemp&&id==2?272:255);}
  }
  uint16_t c=crc16(out.data(),out.size());out.push_back(uint8_t(c)^(failCRC?1:0));out.push_back(c>>8);
  return out;
}
static std::string command(std::string s){
  Serial.out.clear();s+='\n';Serial.rx.assign(s.begin(),s.end());loop();return Serial.out;
}
static void hit(unsigned x,unsigned y,bool active=true){
  uint8_t point[]={uint8_t(0x80+(active?1:0)),0,uint8_t(x),uint8_t(x>>8),uint8_t(y),uint8_t(y>>8),0,0,0};
  std::copy(point,point+9,bench::press);loop();
}
static void tapOn(unsigned x,unsigned y){hit(x,y);hit(x,y,false);}
static void repeat(int n){
  assert(bench::task);bench::steps=n;
  try{bench::task(nullptr);assert(false);}catch(const bench::Stop&){}
}
int main(){
  Serial1.reply=simulate;
  bench::memory=false;assert(!board::begin());bench::memory=true;
  setup();loop();
  assert(storageOK&&displayOK&&workerOK&&bench::refresh>0&&board::touchAddress==0x5d);
  assert(command("INFO").find("touch=5D storage=1 task=1 RTC=0 sites=911")!=std::string::npos);
  assert(command("TEST")=="Replay self-test 10/10\n");
  assert(command("EXPORT").find("BEGIN_CONRAD_CSV\r\nsequence,")==0);
  assert(command("NOOP").empty());
  tapOn(705,448);assert(app.view==View::Setup);
  hit(97,140);hit(97,140);hit(0,0,false);assert(app.probe==Probe::PH);
  for(int i=0;i<4;i++)tapOn(97,140);
  assert(app.probe==Probe::Combo);
  Stamp t{2028,2,29,10,5,18};
  assert(svc.setClock(t));delay(1200);loop();assert(app.now.key()==20280229&&app.now.second==18);
  assert(bench::clock[8]==2);
  bench::clock[4]|=0x80;delay(1100);loop();assert(!app.now.valid());
  assert(svc.setClock(t));delay(1100);loop();assert(app.now.valid());
  bench::allowRTC=false;assert(!svc.setClock(t));bench::allowRTC=true;
  Water v;
  assert(board::settings(Probe::Combo)==Fault::Good);
  assert(board::sample(Probe::Combo,v)==Fault::Good&&v.temp==25.5&&v.ph==6.75&&v.ec==445.6);
  assert(board::settings(Probe::Pair)==Fault::Good&&board::sample(Probe::Pair,v)==Fault::Good&&v.ec==445.6);
  badTemp=true;assert(board::sample(Probe::Pair,v)==Fault::Difference);badTemp=false;
  manual=true;assert(board::settings(Probe::Combo)==Fault::Manual);manual=false;
  badK=true;assert(board::settings(Probe::Conductivity)==Fault::KFactor);badK=false;
  badCoeff=true;assert(board::settings(Probe::Pair)==Fault::Manual);badCoeff=false;
  failCRC=true;assert(board::sample(Probe::PH,v)==Fault::CRC);failCRC=false;
  noData=true;assert(board::settings(Probe::Combo)==Fault::NoReply);noData=false;
  assert(board::settings(Probe::Temperature)==Fault::Good);
  assert(board::sample(Probe::Temperature,v)==Fault::Good&&std::isnan(v.ph)&&v.temp==25.5);
  configReads=0;dataReads=0;
  repeat(16);assert(configReads==4&&dataReads==16);loop();
  assert(app.lastStatus==Fault::Good&&app.stable.size()==1&&app.place.mode==Region::ReadOnly);
  // A late reply to the previous command cannot leak into a new visit.
  svc.recheck();repeat(1);app.restart();loop();assert(!app.stable.size());
  tapOn(73,440);assert(app.view==View::Live);
  for(int n=0;n<5;n++){delay(1010);svc.recheck();repeat(1);loop();}
  assert(app.stable.size()==5&&!app.decision().valid());tapOn(696,371);assert(app.count==1);
  assert(command("EXPORT").find("Combo K=1,Readings only,,,,25.5,6.75,445.6,")!=std::string::npos);
  prefs.allow=false;app.restart();
  for(int n=0;n<5;n++){delay(1010);svc.recheck();repeat(1);loop();}
  tapOn(696,371);assert(app.count==1);prefs.allow=true;
  delay(3300);loop();assert(!app.isFresh&&!app.stable.size());
  // Reset volatile state and call the actual device setup again with saved NVS bytes.
  app.~App();new(&app) App(svc);bench::count=0;refreshAt=0;
  setup();loop();assert(app.count==1&&app.records[0].valid()&&app.now.valid());
  assert(!app.decision().valid()&&app.place.mode==Region::ReadOnly);
  prefs.store["v00"][13]^=0x40;
  app.~App();new(&app) App(svc);bench::count=0;refreshAt=0;
  setup();loop();assert(app.count==0);
  std::printf("Board control test OK, %d simulated read-only Modbus requests, UI, RTC, storage, USB and restart\n",total);
}
