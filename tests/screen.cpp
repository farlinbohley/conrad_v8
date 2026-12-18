#include "App.h"
#include <cassert>
#include <cstdio>
using namespace field;
struct Fake:Services{
  bool ok=true;
  bool setClock(Stamp) override{return ok;}
  bool persistMode(Probe)override{return ok;}
  bool store(const Record&)override{return ok;}
  void recheck()override{}
};
static uint16_t buf[800*480];
int main(int argc,char**argv){
  Fake svc;App a(svc);Screen s(buf);
  auto render=[&](const char* name){
    a.draw(s);
    if(argc<2)return;
    Text path("%s/%s.ppm",argv[1],name);
    FILE* f=fopen(path,"wb");assert(f);fprintf(f,"P6\n800 480\n255\n");
    for(int i=0;i<800*480;i++){
      uint16_t v=buf[i];fputc((v>>11)*255/31,f);fputc(((v>>5)&63)*255/63,f);fputc((v&31)*255/31,f);
    }
    fclose(f);
  };
  render("blank");
  a.now=examples[0].t;
  a.tap(700,445);render("setup");
  a.tap(90,291);render("location");
  a.tap(220,301);render("keypad");
  auto key=[&](int j){a.tap(450+j%3*118,110+j/3*90);};
  auto number=[&](const char* digits){for(;*digits;digits++)key(*digits=='0'?10:*digits=='.'?9:*digits-'1');};
  number("06893830");a.tap(300,400);
  assert(a.place.mode==Region::USSite);a.tap(496,262);
  for(const char* v:{"65.5","66","66","66"}){number(v);a.tap(270,396);}
  assert(a.rain.usable(a.now));a.tap(60,448);
  for(int i=1;i<=5;i++){a.tick(i*1000);a.accept(i*1000,Fault::Good,examples[0].w);}
  assert(a.decision().valid()&&fabs(a.decision().score-examples[0].expected)<1e-5);render("live");
  a.tap(704,380);assert(a.count==1);render("saved");a.tap(224,455);render("check");
  a.tap(412,455);render("replay");
  for(int i=0;i<exampleCount;i++){
    a.tap(412,370);render(Text("lab-%d",i));assert(a.count==1);a.tap(706,362);
  }
  a.tap(510,455);render("log");a.tap(70,447);a.tick(8001);assert(!a.decision().valid());render("stale");
  a.tap(703,436);a.tap(580,183);number("202602291235");a.tap(280,410);render("bad-clock");
  assert(a.view==View::Pad);a.tap(81,401);assert(a.view==View::Setup);
  a.tap(500,154);number("202802291005");a.tap(250,396);
  assert(a.now.key()==20280229&&a.now.hour==10&&!a.rain.day);
  a.tap(192,291);a.tap(500,300);number("37.52901");a.tap(260,400);
  number("77.42015");a.tap(250,390);
  assert(a.place.mapOK()&&a.place.lon<0&&a.place.mode==Region::USMap);
  render("map");
  for(int j=0;j<5;j++){a.tap(91,159);render(Text("probe-%d",j));}
  a.tap(200,285);a.tap(170,175);
  assert(a.place.mode==Region::ReadOnly);a.tap(70,451);
  for(int i=1;i<=5;i++){a.tick(10000+i*1000);a.accept(10000+i*1000,Fault::Good,examples[0].w);}
  assert(!a.decision().valid());render("world");
  a.tap(662,362);a.tap(662,362);assert(a.count==2);render("duplicate");
  a.tap(700,452);a.tap(480,267);number("18");a.tap(242,400);number("4");a.tap(242,400);render("bad-rain");
  assert(a.view==View::Pad);a.tap(100,407);a.tap(28,441);
  for(int j=0;j<14;j++){a.accept(16500,Fault(j),Water{});a.tick(16500);a.draw(s);}
  a.tap(702,440);a.tap(149,266);a.tap(98,400);
  assert(a.view==View::Pad);number("000017");render("site-tag");a.tap(234,407);
  assert(a.place.mode==Region::ReadOnly&&!strcmp(a.place.code,"L000017"));
  assert(!a.stable.size()&&!a.rain.day);a.tap(54,444);
  for(int i=1;i<=5;i++){a.tick(20000+i*1000);a.accept(20000+i*1000,Fault::Good,examples[1].w);}
  assert(!a.decision().valid());render("tagged");a.tap(659,367);
  assert(a.count==3&&a.records[0].model==-1&&!strcmp(a.records[0].site,"L000017"));
  char b[360];printf("%s\n",Record::header());
  for(int j=0;j<a.count;j++){a.records[j].csv(b,sizeof b);puts(b);}
}
