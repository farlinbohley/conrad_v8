// Offline tests only. No serial or hardware dependency.
#include "App.h"
#include <cassert>
#include <cstring>
#include <cstdio>
#include <algorithm>
using namespace field;
static void crc(uint8_t* a,unsigned n){
  uint16_t c=crc16(a,n-2);a[n-2]=c&255;a[n-1]=c>>8;
}
int main(){
  uint16_t regs[5];uint8_t cmd[]={1,3,0,0,0,5,0x85,0xc9};
  Request q(1,0,5);
  assert(!memcmp(q.frame,cmd,8));
  uint8_t reply[]={1,3,10,0x02,0xa3,0x11,0x68,0,0xff,0,0xdf,0,0xf5,0xa5,0x24};
  auto read=[&](){return response(q,reply,sizeof(reply),regs,5);};
  assert(read()==Fault::Good);
  Water v;
  assert(decode(Probe::Combo,regs,5,v)==Fault::Good);
  assert(v.temp==25.5&&v.ph==6.75&&v.ec==445.6);
  assert(response(q,reply,0,regs,5)==Fault::NoReply);
  assert(response(q,reply,4,regs,5)==Fault::Length);
  assert(response(q,reply,sizeof(reply),regs,4)==Fault::Length);
  reply[4]^=4;assert(read()==Fault::CRC);
  reply[4]^=4;reply[0]=2;crc(reply,15);assert(read()==Fault::Address);
  reply[0]=1;reply[2]=8;crc(reply,15);assert(read()==Fault::Length);
  uint8_t error[]={1,0x83,2,0,0};crc(error,5);
  assert(response(q,error,5,regs,5)==Fault::Exception);
  uint8_t ph[]={1,3,4,3,0x16,1,9,0xb8,0xbe};
  Request phq(1,0,2);
  assert(response(phq,ph,9,regs,5)==Fault::CRC);
  crc(ph,9);
  assert(response(phq,ph,9,regs,5)==Fault::Good);
  assert(decode(Probe::PH,regs,2,v)==Fault::Good&&v.ph==7.9&&v.temp==26.5&&!std::isfinite(v.ec));
  assert(decode(Probe::Combo,regs,2,v)==Fault::Type);
  regs[0]=19999;regs[1]=250;assert(decode(Probe::Conductivity,regs,2,v)==Fault::Good&&v.ec==1999.9);
  regs[0]=20000;assert(decode(Probe::Conductivity,regs,2,v)==Fault::Range);
  regs[0]=0;regs[1]=0xff9b;assert(decode(Probe::Temperature,regs,2,v)==Fault::Range&&v.temp==-10.1);
  assert(combine(Water{26.,7.,NAN},Water{25.,NAN,345.},v)==Fault::Good&&v.temp==25.);
  assert(combine(Water{26.1,7.,NAN},Water{25.,NAN,345.},v)==Fault::Difference);
  assert(fabs(ieeeBigEndian(0x3ca3,0xd70a)-.02)<1e-6);
  assert(ieeeBigEndian(0x3f80,0)==1.);
  Window win;
  Water a{24.,7.,300.},w;
  for(int i=0;i<4;i++)win.add(900*i,Probe::Combo,Fault::Good,a);
  assert(!win.get(3500,w));win.add(3600,Probe::Combo,Fault::Good,Water{24.2,7.06,303.});
  assert(win.get(3601,w)&&w.ph==7.&&w.temp==24.&&w.ec==300.);
  assert(!win.get(6601,w)&&win.state(6601)==Fault::Stale);
  win.add(6800,Probe::Combo,Fault::Good,a);assert(win.size()==1);
  win.add(6850,Probe::Combo,Fault::Good,a);assert(win.size()==1);
  win.add(7800,Probe::Combo,Fault::CRC,a);assert(win.size()==0&&!win.get(7800,w));
  for(int i=0;i<5;i++)win.add(9000+i*1000,Probe::Combo,Fault::Good,Water{24.,7.,300.+20*i});
  assert(win.state(13010)==Fault::Moving);
  win.add(14000,Probe::Combo,Fault::Good,Water{});assert(win.state(14000)==Fault::Range);
  for(int i=0;i<5;i++)win.add(0xfffff800u+i*1000,Probe::Combo,Fault::Good,a);
  assert(win.get(2050,w)); // millis rollover
  Stamp t{};uint8_t b[]={0x00,0x34,0x12,0x29,0x02,0x02,0x28};
  assert(decodeRTC(b,t)&&t.key()==20280229&&t.ordinal()==60&&t.weekDay()==2);
  b[0]=0x80;assert(!decodeRTC(b,t));b[0]=0;b[6]=0x26;assert(!decodeRTC(b,t));
  b[6]=0x28;b[1]=0x6a;assert(!decodeRTC(b,t));
  Stamp dt{2026,6,17,13,42};Rain r{dt.key(),{1,2,3,5}};Place p;
  assert(!evaluate(Probe::Combo,dt,a,r,p).valid());
  p.mode=Region::US;assert(evaluate(Probe::Combo,dt,a,r,p).index==7);
  r.mm[1]=.5;assert(!evaluate(Probe::Combo,dt,a,r,p).valid());
  r.day--;assert(evaluate(Probe::Combo,dt,a,r,p).index==6);
  p.mode=Region::USMap;p.lat=22.5;p.lon=114.1;assert(!evaluate(Probe::Combo,dt,a,r,p).valid());
  p.lat=37;p.lon=-77;assert(evaluate(Probe::Combo,dt,a,r,p).index==8);
  assert(evaluate(Probe::PH,dt,Water{23,7,NAN},r,p).index==2);
  assert(!evaluate(Probe::Combo,dt,Water{23,7,NAN},r,p).valid());
  assert(!evaluate(Probe::Combo,dt,Water{23,7,2000},r,p).valid());
  assert(!evaluate(Probe::Combo,Stamp{},a,r,p).valid());
  p.mode=Region::USSite;assert(!evaluate(Probe::Combo,dt,a,r,p).valid());
  for(unsigned i=0;i<packed::siteCount;i++)assert(lookup(packed::sites[i].code)==packed::sites+i);
  assert(!lookup("")&&!lookup("BAD"));
  for(const auto& e:examples){
    strcpy(p.code,e.code);auto y=evaluate(Probe::Combo,e.t,e.w,e.rain,p);
    assert(y.valid()&&fabs(y.score-e.expected)<2e-6);
    assert(evaluate(Probe::Temperature,e.t,{e.w.temp,NAN,NAN},e.rain,p).index==13);
    assert(evaluate(Probe::PH,e.t,{e.w.temp,e.w.ph,NAN},Rain{},p).index==14);
    assert(evaluate(Probe::Conductivity,e.t,{e.w.temp,NAN,e.w.ec},e.rain,p).index==17);
  }
  Record z;z.set(42,Probe::Combo,dt,a,p,r);
  assert(z.valid());z.temp++;assert(!z.valid());
  struct Fake:Services{
    bool setClock(Stamp)override{return true;}
    bool persistMode(Probe)override{return true;}
    bool store(const Record&)override{return true;}
    void recheck()override{}
  } fake;
  App app(fake);
  bool sawSame=false,sawChange=false;
  p.mode=Region::US;
  auto check=[&](Water w){
    Decision d=evaluate(Probe::Combo,dt,w,r,p);
    return sensitivity(Probe::Combo,dt,w,r,p,d);
  };
  assert(check({.25,7,300})==Sensitivity::Edge);
  assert(check({24,7,0})==Sensitivity::NA);
  assert(sensitivity(Probe::Pair,dt,a,r,p,evaluate(Probe::Pair,dt,a,r,p))==Sensitivity::NA);
  for(int i=1;i<=45;i++){
    Water w{3+.8*i,6.5+.025*i,30.+25.*i};
    auto flag=check(w);
    sawSame|=flag==Sensitivity::Same;sawChange|=flag==Sensitivity::Changes;
    z.set(i,Probe::Combo,dt,w,p,r);
    assert(z.valid()&&flag==z.sensitivityFlag);
    char line[360];z.csv(line,sizeof(line));
    assert(std::count(line,line+strlen(line),',')==20&&strstr(line,sensitivityName(flag))!=nullptr);
    app.remember(z);app.remember(z);
  }
  assert(sawSame&&sawChange);
  assert(app.count==32&&app.records[0].sequence==45&&app.records[31].sequence==14);
  for(int i=1;i<32;i++)assert(app.records[i].sequence==45-unsigned(i));
  assert(std::count(Record::header(),Record::header()+strlen(Record::header()),',')==20);
  Place ro;z.set(99,Probe::Temperature,dt,a,ro,Rain{});
  assert(z.model==-1&&z.sensitivityFlag==Sensitivity::NA&&z.valid());
  char line[360];z.csv(line,sizeof(line));
  assert(std::count(line,line+strlen(line),',')==20&&strstr(line,",Readings only,,"));
  z.checksum++;app.remember(z);assert(app.records[0].sequence==45);
  puts("OK sensitivity, ring log, CSV, protocol, CRC, units, limits, stability, freshness, RTC, routing, station lookup, replay, record corruption");
}
