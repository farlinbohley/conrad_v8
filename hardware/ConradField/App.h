#pragma once
#include "Log.h"
#include "Replay.h"
#include "Screen.h"
#include <cstdlib>
#include <cstdarg>

namespace field {
struct Services {
  virtual bool setClock(Stamp t)=0;
  virtual bool persistMode(Probe p)=0;
  virtual bool store(const Record& r)=0;
  virtual void recheck()=0;
};
enum class View:int {Live,Check,Replay,Log,Setup,Location,Pad};
enum class Edit:int {Clock,Station,Lat,Lon,One,Two,Three,Week,Tag};
static const char* const tabs[]={"Live","Check","Replay","Log","Setup"};
class App {
  Services& service;
  char notice[92]{},error[70]{},value[18]{};
  uint32_t noticeEnd=0;
  Edit edit=Edit::Clock;
  double pendingLat=0;
  Rain pendingRain;
  int replay=0,offset=0;
  bool reveal=false,saved=false;
  uint32_t current=0;
  void announce(const char* s){
    snprintf(notice,sizeof(notice),"%s",s);noticeEnd=current+3600;
  }
  void start(Edit e){edit=e;view=View::Pad;value[0]=error[0]=0;}
  void location(const Place& next){
    place=next;rain=Rain{};restart();view=View::Setup;
    announce("Context changed. Prior rain cleared.");
  }
  void invalid(const char* why){snprintf(error,sizeof(error),"%s",why);}
  void commit(){
    if(!value[0]||!strcmp(value,".")){invalid("Enter a value first.");return;}
    if(edit==Edit::Clock){
      if(strlen(value)!=12){invalid("Enter all 12 digits.");return;}
      Stamp t;
      if(sscanf(value,"%4d%2d%2d%2d%2d",&t.year,&t.month,&t.day,&t.hour,&t.minute)!=5 || !t.valid()){
        invalid("Check the date and time.");return;}
      if(!service.setClock(t)){invalid("Clock unavailable. Check RTC.");return;}
      now=t;rain=Rain{};view=View::Setup;saved=false;announce("Local clock set. Prior rain cleared.");return;
    }
    if(edit==Edit::Tag){
      Place next;
      snprintf(next.code,sizeof(next.code),"L%.8s",value);
      location(next);announce("Site tag saved. Readings only.");
      return;
    }
    if(edit==Edit::Station){
      const Site* site=lookup(value);
      if(!site){invalid("Unknown code. Keep leading zeros.");return;}
      Place next;next.mode=Region::USSite;
      snprintf(next.code,sizeof(next.code),"%s",site->code);
      location(next);announce(site->name);return;
    }
    char* end=nullptr;
    double v=strtod(value,&end);
    if(!end||*end||v<0||!std::isfinite(v)){invalid("Check the number.");return;}
    if(edit==Edit::Lat){
      if(v<24||v>50){invalid("Enter 24 to 50 degrees north.");return;}
      pendingLat=v;start(Edit::Lon);return;
    }
    if(edit==Edit::Lon){
      if(v<66||v>125){invalid("Enter 66 to 125 degrees west.");return;}
      Place next;next.mode=Region::USMap;next.lat=pendingLat;next.lon=-v;location(next);return;
    }
    int k=int(edit)-int(Edit::One);
    if(v>5000||(k&&v<pendingRain.mm[k-1])){
      invalid("Use increasing totals up to 5000.");return;}
    if(!now.valid()||pendingRain.day!=now.key()){
      view=View::Setup;announce("Date changed. Start the rain entry again.");return;
    }
    pendingRain.mm[k]=v;
    if(k<3){start(Edit(int(edit)+1));return;}
    if(pendingRain.valid()){
      rain=pendingRain;view=View::Setup;saved=false;announce("Prior rain saved for this date and location.");
    }
  }
  void input(int x,int y){
    if(inside(x,y,24,376,146,65)){view=View::Setup;return;}
    if(inside(x,y,184,376,210,65)){commit();return;}
    if(!inside(x,y,425,84,354,360))return;
    int row=(y-84)/90,col=(x-425)/118;
    if((x-425)%118>=108||(y-84)%90>=80)return;
    char c="123456789.0<"[row*3+col];
    error[0]=0;
    size_t n=strlen(value);
    if(c=='<'){if(n)value[n-1]=0;return;}
    bool integer=edit==Edit::Clock||edit==Edit::Station||edit==Edit::Tag;
    const char* dot=strchr(value,'.');
    if(c=='.'&&(dot||integer))return;
    if(dot && n-size_t(dot-value)>size_t((edit==Edit::Lat||edit==Edit::Lon)?5:1))return;
    if(n>=size_t(edit==Edit::Station?15:edit==Edit::Clock?12:edit==Edit::Tag?8:10))return;
    value[n]=c;value[n+1]=0;
  }
  void save(){
    Water w;
    if(!now.valid()){announce("Set the local clock in Setup.");return;}
    if(!stable.get(current,w)){announce("Wait for five stable, valid readings.");return;}
    if(saved){announce("Already saved. Tap New for another reading.");return;}
    Record rec{};
    rec.set(count?records[0].sequence+1:1,probe,now,w,place,rain);
    if(!rec.valid()||!service.store(rec)){announce("Log unavailable. Record was not saved.");return;}
    remember(rec);saved=true;offset=0;
    announce("Saved in Log. Tap New before the next reading.");
  }
  void setupTap(int x,int y){
    if(inside(x,y,20,87,372,131)){
      probe=Probe((int(probe)+1)%5);
      restart();
      bool ok=service.persistMode(probe);
      announce(ok?"Probe profile saved. Verify your hardware.":"Changed for this session only.");return;
    }
    if(inside(x,y,408,87,372,131)){start(Edit::Clock);return;}
    if(inside(x,y,20,230,372,129)){view=View::Location;return;}
    if(inside(x,y,408,230,372,129)){
      if(inside(x,y,638,295,134,56)){rain=Rain{};saved=false;announce("Using the no-rain-data model.");return;}
      if(!now.valid()){announce("Set the clock before entering rain.");return;}
      pendingRain=Rain{};pendingRain.day=now.key();start(Edit::One);
    }
  }
  void locationTap(int x,int y){
    if(inside(x,y,20,139,370,104)){location(Place{});return;}
    if(inside(x,y,410,139,370,104)){Place next;next.mode=Region::US;location(next);return;}
    if(inside(x,y,20,257,370,104)){start(Edit::Station);return;}
    if(inside(x,y,410,257,370,104)){start(Edit::Lat);return;}
    if(inside(x,y,20,383,370,60)){start(Edit::Tag);return;}
    if(inside(x,y,410,383,370,60))view=View::Setup;
  }
public:
  View view=View::Live;
  Probe probe=Probe::Combo;
  Place place;
  Stamp now;
  Window stable;
  Rain rain;
  Water last;
  Fault lastStatus=Fault::NoReply;
  uint32_t lastAt=0;
  Record records[logCapacity]{};
  int count=0;
  bool isFresh=false;
  explicit App(Services& svc):service(svc){}
  void remember(const Record& r){
    if(!r.valid())return;
    int at=0;
    while(at<count&&records[at].sequence>r.sequence)at++;
    if(at==logCapacity||(at<count&&records[at].sequence==r.sequence))return;
    if(count<logCapacity)count++;
    for(int j=count-1;j>at;j--)records[j]=records[j-1];
    records[at]=r;
  }
  void restart(){
    saved=false;last=Water{};isFresh=false;lastStatus=Fault::NoReply;
    stable.reset();service.recheck();
  }
  void tick(uint32_t ms){
    current=ms;
    if(notice[0]&&int32_t(current-noticeEnd)>=0)notice[0]=0;
    if(isFresh&&uint32_t(ms-lastAt)>3000){
      stable.reset(Fault::Stale);last=Water{};lastStatus=Fault::Stale;isFresh=false;
    }
    if(now.valid()&&rain.day&&rain.day!=now.key())rain=Rain{};
  }
  void accept(uint32_t ms,Fault f,const Water& water){
    lastStatus=f;lastAt=ms;isFresh=true;
    last=(f==Fault::Good||f==Fault::Range)?water:Water{};
    stable.add(ms,probe,f,water);
  }
  Decision decision()const{
    Water w;return stable.get(current,w)?evaluate(probe,now,w,rain,place):Decision{};
  }
  void tap(int x,int y){
    if(x<0||x>=800||y<0||y>=480)return;
    notice[0]=0;
    if(view==View::Pad){input(x,y);return;}
    if(view==View::Location){locationTap(x,y);return;}
    if(y>=416){view=View(x/160);offset=0;return;}
    if(view==View::Setup){setupTap(x,y);return;}
    if(view==View::Replay){
      if(inside(x,y,20,342,166,59)){replay=(replay+exampleCount-1)%exampleCount;reveal=false;}
      if(inside(x,y,614,342,166,59)){replay=(replay+1)%exampleCount;reveal=false;}
      if(inside(x,y,198,342,404,59))reveal=!reveal;
    }else if(view==View::Live){
      if(inside(x,y,20,346,129,56)){restart();announce("New reading. Waiting for the probe.");}
      if(inside(x,y,614,346,166,56))save();
    }else if(view==View::Check){
      if(inside(x,y,602,343,178,59)){restart();announce("Probe settings will be checked again.");}
    }else if(view==View::Log){
      if(inside(x,y,20,346,125,55)&&offset>=4)offset-=4;
      if(inside(x,y,655,346,125,55)&&offset+4<count)offset+=4;
    }
  }
  void draw(Screen& s)const;
};
}
#include "Views.h"
