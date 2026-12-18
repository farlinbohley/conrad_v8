// Conrad Field V8. Waveshare ESP32-S3-Touch-LCD-4.3B and 4.3B-BOX (16 MB flash, OPI PSRAM).
// USB CDC on boot. No Wi-Fi, internet, SD card or computer needed in the field.
#include "Board.h"
#include "App.h"
#include <Preferences.h>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>
#include <freertos/queue.h>
using namespace field;

struct ModeMessage { Probe probe; uint32_t generation; };
struct Packet { uint32_t generation,at; Fault status; Water water; };
static QueueHandle_t modeBox=nullptr,sensorBox=nullptr;
static uint32_t generation=0;
static Preferences prefs;
static bool storageOK=false,displayOK=false,trustClock=false,workerOK=false;
static uint32_t refreshAt=0;

struct Device:Services{
  bool setClock(Stamp t)override{
    if(!board::setClock(t))return false;
    trustClock=true;
    if(storageOK)prefs.putBool("rtcSet",true);
    return true;
  }
  bool persistMode(Probe p)override{return storageOK&&prefs.putUChar("probe",uint8_t(p))==1;}
  bool store(const Record& r)override{
    if(!storageOK||!r.valid())return false;
    Text key("v%02lu",(unsigned long)((r.sequence-1)%logCapacity));
    if(prefs.putBytes(key,&r,sizeof r)!=sizeof r)return false;
    Record readback{};
    return prefs.getBytes(key,&readback,sizeof readback)==sizeof readback&&readback.valid()&&readback.sequence==r.sequence;
  }
  void recheck()override;
};
static Device svc;
static App app(svc);

void Device::recheck(){
  if(!workerOK)return;
  ModeMessage cmd{app.probe,++generation};
  xQueueOverwrite(modeBox,&cmd);
}

// Blocking Modbus exchanges run off the UI thread. Ignore a reply if the selected profile changed.
static void probeLoop(void*){
  ModeMessage active{};
  unsigned rounds=0;
  bool verified=false;
  for(;;){
    ModeMessage cmd{};
    if(xQueueReceive(modeBox,&cmd,active.generation?pdMS_TO_TICKS(1000):portMAX_DELAY)==pdTRUE){
      active=cmd;verified=false;rounds=0;
    }
    if(!active.generation)continue;
    Packet packet{};
    packet.generation=active.generation;
    if(!verified||rounds>=15){
      packet.status=board::settings(active.probe);
      verified=packet.status==Fault::Good;
      rounds=0;
    }
    if(verified){
      packet.status=board::sample(active.probe,packet.water);
      verified=packet.status==Fault::Good||packet.status==Fault::Range;
      ++rounds;
    }
    packet.at=millis();
    xQueueOverwrite(sensorBox,&packet);
  }
}

static void serialRequest(){
  static char text[32]={};
  static size_t n=0;
  int limit=64;
  while(limit-->0&&Serial.available()){
    int c=Serial.read();
    if(c=='\n'||c=='\r'){
      text[n]=0;
      if(!strcmp(text,"EXPORT")){
        Serial.println("BEGIN_CONRAD_CSV");
        Serial.println(Record::header());
        for(int j=app.count-1;j>=0;--j){
          char row[360];app.records[j].csv(row,sizeof row);Serial.println(row);
        }
        Serial.println("END_CONRAD_CSV");
      }else if(!strcmp(text,"INFO")){
        Serial.printf("Conrad Field %s display=%d touch=%02X storage=%d task=%d RTC=%d sites=%u\n",
          packed::buildId,int(displayOK),board::touchAddress,int(storageOK),int(workerOK),int(trustClock),unsigned(packed::siteCount));
      }else if(!strcmp(text,"TEST")){
        int passed=0;
        for(const auto& a:examples){
          Place us;us.mode=Region::USSite;snprintf(us.code,sizeof(us.code),"%s",a.code);
          const auto d=evaluate(Probe::Combo,a.t,a.w,a.rain,us);
          if(d.valid()&&fabs(d.score-a.expected)<1.e-5)++passed;
        }
        Serial.printf("Replay self-test %d/%d\n",passed,exampleCount);
      }
      n=0;
    }else if(c>=32&&c<127&&n<sizeof(text)-1)text[n++]=char(c);
  }
}

void setup(){
  Serial.begin(115200);
  storageOK=prefs.begin("cfield8",false);
  if(storageOK){
    trustClock=prefs.getBool("rtcSet",false);
    uint8_t p=prefs.getUChar("probe",0);
    if(p<=uint8_t(Probe::Pair))app.probe=Probe(p);
    for(int i=0;i<logCapacity;++i){
      Text key("v%02d",i);Record r{};
      if(prefs.isKey(key)&&prefs.getBytesLength(key)==sizeof r&&prefs.getBytes(key,&r,sizeof r)==sizeof r)app.remember(r);
    }
  }
  displayOK=board::begin();
  if(!displayOK){Serial.println("4.3B panel unavailable. Check board type and OPI PSRAM.");return;}
  modeBox=xQueueCreate(1,sizeof(ModeMessage));
  sensorBox=xQueueCreate(1,sizeof(Packet));
  if(modeBox&&sensorBox)workerOK=xTaskCreatePinnedToCore(probeLoop,"Water",6144,nullptr,1,nullptr,0)==pdPASS;
  svc.recheck();
}

void loop(){
  serialRequest();
  if(!displayOK){delay(25);return;}
  uint32_t ms=millis();
  bool redraw=int32_t(ms-refreshAt)>=0;
  if(redraw){
    if(!trustClock||!board::readRTC(app.now))app.now=Stamp{};
    refreshAt=ms+1000;
  }
  Packet p{};
  if(workerOK&&xQueueReceive(sensorBox,&p,0)==pdTRUE&&p.generation==generation){
    app.accept(p.at,p.status,p.water);
    if(app.view==View::Live||app.view==View::Check)redraw=true;
  }
  app.tick(millis());
  int x,y;
  if(board::tap(x,y)){app.tap(x,y);redraw=true;}
  if(redraw){
    Screen screen(board::pixels);
    app.draw(screen);
    if(!board::touchAddress||!workerOK){
      screen.rect(0,411,800,69,Cream);
      screen.center(400,434,!board::touchAddress?"Touch unavailable. Check the 4.3B revision.":"Probe task could not start. Restart the device.",Title,Rust);
    }
    board::present();
  }
  delay(12);
}
