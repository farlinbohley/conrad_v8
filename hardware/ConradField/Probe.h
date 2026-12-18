#pragma once
// Read-only Renke water probes over auto-direction RS485, 4800 8N1.
// The field application sends only function 03 reads. Ask the seller to set addresses.
#include <stdint.h>
#include <stddef.h>
#include <cmath>
#include <string.h>
#include <algorithm>

namespace field {
enum class Probe : uint8_t { Combo, PH, Conductivity, Temperature, Pair };
enum class Fault : uint8_t { Good, NoReply, Length, CRC, Address, Exception, Type, Range, Manual, KFactor, Difference, Moving, Stale, Warmup };
inline const char* faultText(Fault f) {
  switch (f) {
    case Fault::Good: return "Stable";
    case Fault::NoReply: return "Waiting for probe";
    case Fault::Length: return "Incomplete frame";
    case Fault::CRC: return "Checksum error";
    case Fault::Address: return "Wrong device ID";
    case Fault::Exception: return "Modbus exception";
    case Fault::Type: return "Check probe type";
    case Fault::Range: return "Outside range";
    case Fault::Manual: return "Enable auto temp";
    case Fault::KFactor: return "Check K=1 setting";
    case Fault::Difference: return "Temperatures differ";
    case Fault::Moving: return "Settling";
    case Fault::Stale: return "Reading expired";
    case Fault::Warmup: return "Collecting readings";
  }
  return "Check probe";
}
inline uint16_t crc16(const uint8_t* data, size_t n) {
  uint16_t crc=0xffff;
  while(n--) {
    crc^=*data++;
    for(unsigned bit=0;bit<8;bit++) crc=(crc>>1)^((crc&1)?0xa001:0);
  }
  return crc;
}
struct Request {
  uint8_t frame[8];
  Request(uint8_t id,uint16_t reg,uint16_t length) :
    frame{id,3,(uint8_t)(reg>>8),(uint8_t)reg,(uint8_t)(length>>8),(uint8_t)length,0,0} {
    uint16_t c=crc16(frame,6); frame[6]=c&255; frame[7]=c>>8;
  }
};
struct Water {
  double temp=NAN, ph=NAN, ec=NAN;
};
inline bool hasPH(Probe p) {return p==Probe::Combo || p==Probe::Pair || p==Probe::PH;}
inline bool hasEC(Probe p) {return p==Probe::Combo || p==Probe::Pair || p==Probe::Conductivity;}
inline Fault response(const Request& q,const uint8_t* buf,size_t n,uint16_t* regs,size_t cap) {
  if (!n) return Fault::NoReply;
  if (n<5) return Fault::Length;
  if (crc16(buf,n)!=0) return Fault::CRC;
  if (buf[0]!=q.frame[0]) return Fault::Address;
  if (buf[1]==(q.frame[1]|0x80)) return Fault::Exception;
  if (buf[1]!=q.frame[1]) return Fault::Type;
  size_t count=q.frame[4]*256u+q.frame[5];
  if (buf[1]!=3 || !regs || count>cap || !count || n!=5+2*count || buf[2]!=2*count) return Fault::Length;
  for(size_t i=0;i<count;i++) regs[i]=uint16_t(buf[3+2*i])*256u+buf[4+2*i];
  return Fault::Good;
}
inline Fault decode(Probe mode,const uint16_t* r,size_t count, Water& v) {
  v=Water{};
  if(!r || count!=(mode==Probe::Combo?5u:2u) || mode==Probe::Pair) return Fault::Type;
  v.temp=int16_t(r[mode==Probe::Combo?2:1])/10.;
  if(hasPH(mode)) v.ph=r[0]/100.;
  if(hasEC(mode)) v.ec=r[mode==Probe::Combo?1:0]/10.;
  // K=1 only. Treat saturation as missing, never clamp a higher EC down to scale.
  if(v.temp<0 || v.temp>45 || (hasPH(mode) && (v.ph<2 || v.ph>12)) ||
     (hasEC(mode) && (v.ec<1 || v.ec>=2000))) return Fault::Range;
  return Fault::Good;
}
inline Fault combine(const Water& ph,const Water& ec,Water& out) {
  out=Water{};
  if(!std::isfinite(ph.temp)||!std::isfinite(ec.temp)||!std::isfinite(ph.ph)||!std::isfinite(ec.ec)) return Fault::Range;
  if(fabs(ph.temp-ec.temp)>1.0) return Fault::Difference;
  out={ec.temp,ph.ph,ec.ec}; return Fault::Good;
}
inline double ieeeBigEndian(uint16_t high,uint16_t low) {
  uint32_t raw=(uint32_t(high)<<16)|low; float f=0;
  static_assert(sizeof(raw)==sizeof(f),"32-bit float required");
  memcpy(&f,&raw,4); return f;
}
// 5 consecutive samples, each approximately 1 second apart. Discard the window on any error.
class Window {
  static constexpr unsigned N=5;
  Water samples[N];
  unsigned k=0,fill=0;
  uint32_t last=0;
  Fault status=Fault::NoReply;
  Water median;
  static double middle(double* a,double& span) {
    std::sort(a,a+N); span=a[N-1]-a[0]; return a[N/2];
  }
public:
  unsigned size() const {return fill;}
  void reset(Fault f=Fault::NoReply) {k=fill=0;status=f;median=Water{};}
  Fault state(uint32_t clock) const {
    if(fill && uint32_t(clock-last)>3000) return Fault::Stale;
    return status;
  }
  bool get(uint32_t clock,Water& out) const {
    if(state(clock)!=Fault::Good){out=Water{};return false;}
    out=median;return true;
  }
  void add(uint32_t clock,Probe mode,Fault f,const Water& v) {
    if(f!=Fault::Good){reset(f);return;}
    if(!std::isfinite(v.temp) || v.temp<0 || v.temp>45 ||
       (hasPH(mode)&&(!std::isfinite(v.ph)||v.ph<2||v.ph>12)) ||
       (hasEC(mode)&&(!std::isfinite(v.ec)||v.ec<1||v.ec>=2000))) {reset(Fault::Range);return;}
    if(fill && uint32_t(clock-last)>3000) reset(Fault::Stale);
    if(fill && uint32_t(clock-last)<500) return;
    last=clock; samples[k]=v;k=(k+1)%N;
    if(fill<N) fill++;
    if(fill<N){status=Fault::Warmup;return;}
    double t[N],ph[N],ec[N],ts=0,ps=0,es=0;
    for(unsigned i=0;i<N;i++){t[i]=samples[i].temp;ph[i]=samples[i].ph;ec[i]=samples[i].ec;}
    median={middle(t,ts),hasPH(mode)?middle(ph,ps):NAN,hasEC(mode)?middle(ec,es):NAN};
    status=(ts>.41||ps>.101||es>std::max(10.,median.ec*.04))?Fault::Moving:Fault::Good;
  }
};
}
