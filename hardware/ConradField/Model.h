#pragma once
// Identical feature slots and strict comparisons on ESP32-S3 and the desktop test runner.
#include <cmath>
#include <cstring>
#include <stdint.h>
#include "Clock.h"
#include "Probe.h"
#include "Packed.h"

namespace field {
constexpr int featureCount=36;
using packed::Site;
inline const Site* lookup(const char* code) {
  if(!code||!*code)return nullptr;
  size_t a=0,b=packed::siteCount;
  while(a<b){
    size_t m=(a+b)/2;
    int c=strcmp(code,packed::sites[m].code);
    if(!c)return &packed::sites[m];
    if(c<0)b=m;else a=m+1;
  }
  return nullptr;
}
struct Rain {
  int day=0;
  double mm[4]={};
  bool valid() const {
    double p=0;
    for(double v:mm){if(!std::isfinite(v)||v<p||v>5000)return false;p=v;}
    return day>0;
  }
  bool usable(const Stamp& t)const{return t.valid() && day==t.key() && valid();}
};
enum class Region : uint8_t {ReadOnly,US,USMap,USSite};
struct Place {
  Region mode=Region::ReadOnly;
  double lat=0,lon=0;
  char code[16]={};
  bool mapOK() const {
    return std::isfinite(lat)&&std::isfinite(lon)&&lat>=24&&lat<=50&&lon>=-125&&lon<=-66;
  }
};
struct Decision {
  int index=-1;
  double score=NAN;
  bool valid()const{return index>=0 && index<packed::headCount && std::isfinite(score);}
  const char* name()const{return valid()?packed::heads[index].name:"readings";}
  double threshold()const{return valid()?packed::heads[index].threshold:NAN;}
  double review()const{return valid()?packed::heads[index].review:NAN;}
  const char* label()const{
    if(!valid())return "Readings only";
    if(score>=threshold())return "Flagged";
    if(score>=review())return "Review band";
    return "Below cutoff";
  }
};

inline void features(float* x,const Stamp& t,const Water& w,const Rain& rain,double lat,double lon,const Site* station){
  for(int i=0;i<featureCount;i++)x[i]=NAN;
  const double ec=log1p(w.ec),radians=t.ordinal()*2.0*3.14159265358979323846/365.25;
  x[0]=w.temp;x[1]=w.ph;x[2]=ec;
  x[3]=sin(radians);x[4]=cos(radians);
  x[5]=(3600*t.hour+60*t.minute+t.second)/3600.;
  if(rain.usable(t)){
    double a=rain.mm[0],b=rain.mm[1],c=rain.mm[2],s=rain.mm[3];
    for(int j=0;j<4;j++)x[6+j]=log1p(rain.mm[j]);
    x[10]=log1p(b-a);x[11]=log1p(c-b);x[12]=log1p(s-c);
    x[13]=log1p(.48*a+.27*b+.18*c+.07*s);
  }
  x[14]=lat;x[15]=lon; // Slot 16 reserved for a separate optical study, never used.
  if(station && t.month>=1 && t.month<=12){
    const double* h=station->history;
    x[14]=h[0];x[15]=h[1];
    for(int k=0;k<8;k++)x[17+k]=h[k+2];
    x[25]=ec-h[5];x[26]=w.ph-h[6];x[27]=w.temp-h[7];
    const float* m=station->seasonal[t.month-1];
    for(int k=0;k<5;k++)x[28+k]=m[k];
    x[33]=ec-double(m[2]);x[34]=w.ph-double(m[3]);x[35]=w.temp-double(m[4]);
  }
}

inline double infer(int index,const float* x){
  if(index<0||index>=packed::headCount)return NAN;
  int kind=index/2,meters=kind>=6?kind-6:kind;
  if(!std::isfinite(x[0])||!std::isfinite(x[3])||!std::isfinite(x[4])||!std::isfinite(x[5]))return NAN;
  if(meters!=0&&meters!=2&&!std::isfinite(x[1]))return NAN;
  if(meters>=2&&!std::isfinite(x[2]))return NAN;
  if(index%2)for(int k=6;k<14;k++)if(!std::isfinite(x[k]))return NAN;
  if(kind>=4&&(!std::isfinite(x[14])||!std::isfinite(x[15])))return NAN;
  if(kind>=5)for(int k=17;k<featureCount;k++){
    if((k==25||k==33)&&meters<2)continue;
    if((k==26||k==34)&&(meters==0||meters==2))continue;
    if(!std::isfinite(x[k]))return NAN;
  }
  const auto& h=packed::heads[index];
  double result=0;
  for(int i=h.begin;i<h.end;i++){
    const auto& m=packed::parts[i];
    const uint8_t* p=packed::forest+m.offset;
    float total=m.base;
    for(unsigned tree=0;tree<m.rounds;tree++){
      uint8_t n=*p++;
      const uint8_t* node=p;
      for(int level=0;;level++){
        if(level>7||node>=p+6*n)return NAN;
        float number;
        memcpy(&number,node,sizeof(float));
        unsigned k=node[4];
        if(k==255){total+=number;break;}
        if(k>=featureCount||!std::isfinite(x[k]))return NAN;
        node=p+6*(node[5]+(x[k]<number ? 0:1));
      }
      p+=6*n;
    }
    double value=m.classifier?double(1.f/(1.f+expf(-total))):.5*erfc((log10(236.)-double(total))*1.4142135623730951);
    result+=double(m.weight)*value;
  }
  return result;
}
inline Decision evaluate(Probe mode,const Stamp& t,const Water& w,const Rain& rain,const Place& place){
  if(!t.valid()||place.mode==Region::ReadOnly||!std::isfinite(w.temp)||w.temp<0||w.temp>45)return {};
  if(hasPH(mode)&&(!std::isfinite(w.ph)||w.ph<2||w.ph>12))return {};
  if(hasEC(mode)&&(!std::isfinite(w.ec)||w.ec<1||w.ec>=2000))return {};
  const Site* s=place.mode==Region::USSite?lookup(place.code):nullptr;
  if(place.mode==Region::USSite&&!s)return {};
  if(place.mode==Region::USMap&&!place.mapOK())return {};
  int group=mode==Probe::Temperature?0:mode==Probe::PH?1:mode==Probe::Conductivity?2:
            s?5:place.mode==Region::USMap?4:3;
  if(s&&group<3)group+=6;  // V8.1 compact station profiles
  if(rain.day==t.key()&&!rain.valid())return {};
  float x[featureCount];
  features(x,t,w,rain,place.lat,place.lon,s);
  int index=2*group+rain.usable(t);
  double p=infer(index,x);
  return std::isfinite(p)?Decision{index,p}:Decision{};
}
// Conservative sensitivity screen for the single K=1 combo probe only.
// These eight corners illustrate possible sensitivity. They are not confidence intervals.
enum class Sensitivity : uint8_t {NA, Same, Changes, Edge};
inline Sensitivity sensitivity(Probe probe,const Stamp& t,const Water& w,const Rain& r,const Place& place,const Decision& d){
  if(probe!=Probe::Combo||!d.valid())return Sensitivity::NA;
  if(w.temp<.5||w.temp>44.5||w.ph<2.15||w.ph>11.85||w.ec<21||w.ec>=1980)return Sensitivity::Edge;
  for(int i=0;i<8;i++){
    Water extreme{w.temp+((i&1)?.5:-.5),w.ph+((i&2)?.15:-.15),w.ec+((i&4)?20.:-20.)};
    auto a=evaluate(probe,t,extreme,r,place);
    if(!a.valid())return Sensitivity::Edge;
    if((a.score>=a.threshold())!=(d.score>=d.threshold())||(a.score>=a.review())!=(d.score>=d.review()))
      return Sensitivity::Changes;
  }
  return Sensitivity::Same;
}
inline const char* sensitivityName(Sensitivity f){
  return f==Sensitivity::Changes?"recheck":f==Sensitivity::Edge?"near limit":f==Sensitivity::Same?"same at corners":"";
}
}
