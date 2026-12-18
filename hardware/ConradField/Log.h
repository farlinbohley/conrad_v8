#pragma once
#include "Model.h"
namespace field {
constexpr int logCapacity=32;
inline const char* probeName(Probe p){
  switch(p){
    case Probe::Combo:return "Combo K=1";
    case Probe::PH:return "pH + temp";
    case Probe::Conductivity:return "EC K=1 + temp";
    case Probe::Temperature:return "Temperature";
    case Probe::Pair:return "Two probes";
  }
  return "Unknown";
}
inline const char* regionName(Region r){
  switch(r){
    case Region::ReadOnly:return "Readings only";
    case Region::US:return "US / no location";
    case Region::USMap:return "US / coordinates";
    case Region::USSite:return "US / station";
  }
  return "Readings only";
}
struct Record {
  uint32_t sequence,format;
  char timestamp[20],site[16],build[13];
  uint8_t probe,region,wet;
  Sensitivity sensitivityFlag;
  int8_t model;
  uint16_t temp,ph,ec,mm[4],standard,review;
  int32_t latitude,longitude;
  double score;
  uint16_t checksum;
  void seal(){
    checksum=crc16(reinterpret_cast<const uint8_t*>(this),offsetof(Record,checksum));
  }
  bool valid()const{
    return sequence>0 && format==0x43463802 && probe<=4 && region<=3 && model>=-1 && model<packed::headCount &&
       !timestamp[19]&&!site[15]&&!build[12]&&checksum==crc16(reinterpret_cast<const uint8_t*>(this),offsetof(Record,checksum));
  }
  void set(uint32_t seq,Probe mode,const Stamp& t,const Water& w,const Place& place,const Rain& rain){
    memset(this,0,sizeof(*this));format=0x43463802;sequence=seq;
    t.print(timestamp,sizeof(timestamp),true);
    snprintf(build,sizeof(build),"%s",packed::buildId);
    probe=uint8_t(mode);region=uint8_t(place.mode);
    temp=uint16_t(lround(w.temp*10));
    ph=hasPH(mode)?uint16_t(lround(w.ph*100)):65535;
    ec=hasEC(mode)?uint16_t(lround(w.ec*10)):65535;
    if(place.mode==Region::USSite||(place.mode==Region::ReadOnly&&place.code[0]=='L'))snprintf(site,sizeof(site),"%s",place.code);
    if(place.mode==Region::USMap){latitude=lround(place.lat*100000.);longitude=lround(place.lon*100000.);}
    if(rain.usable(t)){wet=1;for(int i=0;i<4;i++)mm[i]=uint16_t(lround(rain.mm[i]*10));}
    const auto d=evaluate(mode,t,w,rain,place);
    model=d.valid()?d.index:-1;score=d.score;
    sensitivityFlag=sensitivity(mode,t,w,rain,place,d);
    if(d.valid()){standard=lround(d.threshold()*1000);review=lround(d.review()*1000);}
    seal();
  }
  const char* status()const{
    if(model<0)return "Readings only";
    return score>=standard/1000.?"Flagged":score>=review/1000.?"Review band":"Below cutoff";
  }
  static const char* header(){
    return "sequence,local_time,probe,context,site_code,latitude,longitude,water_temp_c,ph,specific_conductance_us_cm,rain_1d_mm,rain_2d_mm,rain_3d_mm,rain_7d_mm,model,score,threshold,review_threshold,status,tolerance_check,build";
  }
  void csv(char* dest,size_t capacity)const{
    char vph[16]{},vec[16]{},lat[18]{},lon[18]{},totals[60]=",,,",results[90]=",,,";
    if(ph!=65535)snprintf(vph,sizeof(vph),"%.2f",ph/100.);
    if(ec!=65535)snprintf(vec,sizeof(vec),"%.1f",ec/10.);
    if(region==uint8_t(Region::USMap)){
      snprintf(lat,sizeof(lat),"%.5f",latitude/100000.);
      snprintf(lon,sizeof(lon),"%.5f",longitude/100000.);
    }
    if(wet)snprintf(totals,sizeof(totals),"%.1f,%.1f,%.1f,%.1f",mm[0]/10.,mm[1]/10.,mm[2]/10.,mm[3]/10.);
    if(model>=0)snprintf(results,sizeof(results),"%s,%.12g,%.3f,%.3f",packed::heads[model].name,score,standard/1000.,review/1000.);
    snprintf(dest,capacity,"%lu,%s,%s,%s,%s,%s,%s,%.1f,%s,%s,%s,%s,%s,%s,%s",(unsigned long)sequence,timestamp,
      probeName(Probe(probe)),regionName(Region(region)),site,lat,lon,temp/10.,vph,vec,totals,results,status(),sensitivityName(sensitivityFlag),build);
  }
};
static_assert(sizeof(Record)<=128,"NVS record budget");
}
