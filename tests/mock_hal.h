#pragma once
// Desktop-only deterministic peripherals for exercising the unmodified .ino file.
// This is not a board simulator. Values are data-sheet fixtures, never observations.
#include <algorithm>
#include <array>
#include <cassert>
#include <cstring>
#include <cstdint>
#include <cstdlib>
#include <cstdio>
#include <cmath>
#include <deque>
#include <map>
#include <string>
#include <vector>
#include <functional>
#include <limits>
namespace bench {
inline uint32_t ms=0;
inline bool memory=true;
inline int refresh=0;
inline std::array<uint8_t,32> clock{};
inline uint8_t press[9]{};
inline bool allowRTC=true,allowTouch=true;
struct Stop {};
}
constexpr int SERIAL_8N1=98,INPUT=0,OUTPUT=1,LOW=0;
inline uint32_t millis(){return bench::ms;}
inline void delay(uint32_t n){bench::ms+=n;}
inline bool psramFound(){return bench::memory;}
inline void pinMode(int pin,int val){assert(pin==4&&(val==1||val==0));}
inline void digitalWrite(int pin,int val){assert(pin==4&&val==LOW);}
struct WireMock{
  std::vector<uint8_t> tx;
  std::deque<unsigned> rx;
  uint8_t slave=0;
  bool begin(int data,int clk,int hz){assert(data==8&&clk==9&&hz==400000);return true;}
  void setTimeOut(int ms){assert(ms>0);}
  void beginTransmission(uint8_t a){slave=a;tx.clear();}
  void write(const uint8_t* b,size_t n){tx.assign(b,b+n);}
  int endTransmission(bool stop){
    assert(!tx.empty());
    if(slave==0x51){
      if(!bench::allowRTC)return 1;
      assert(tx[0]+tx.size()-1<=bench::clock.size());
      if(stop)std::copy(tx.begin()+1,tx.end(),bench::clock.begin()+tx[0]);
    }else if(slave==0x5d||slave==0x14){
      if(!bench::allowTouch||slave==0x14)return 1;
      if(stop){assert(tx.size()==3&&tx[1]==0x4e&&tx[2]==0);bench::press[0]=0;}
    }else assert((slave==0x24||slave==0x38)&&tx.size()==1&&stop);
    return 0;
  }
  size_t requestFrom(uint8_t who,size_t n,bool stop){
    assert(stop&&slave==who&&rx.empty());
    if(who==0x51){assert(tx.size()==1&&n==11);rx.assign(bench::clock.begin()+tx[0],bench::clock.begin()+tx[0]+n);}
    else if(who==0x5d){
      assert(tx.size()==2&&tx[0]==0x81);
      if(tx[1]==0x40){assert(n==4);rx={'9','1','1',0};}
      else {assert(tx[1]==0x4e&&n==9);rx.assign(bench::press,bench::press+n);}
    }else return 0;
    return rx.size();
  }
  int read(){assert(!rx.empty());int a=rx.front();rx.pop_front();return a;}
} inline Wire;
struct SerialMock {
  std::deque<unsigned> rx;
  std::string out;
  std::function<std::vector<uint8_t>(std::vector<uint8_t>)> reply;
  void begin(int baud){assert(baud==115200);}
  void begin(int baud,int format,int receive,int send){assert(baud==4800&&format==SERIAL_8N1&&receive==43&&send==44);}
  int available(){return int(rx.size());}
  int read(){assert(!rx.empty());int c=rx.front();rx.pop_front();return c;}
  void flush(){}
  size_t write(const uint8_t* d,size_t len){
    assert(rx.empty());
    auto wire=reply(std::vector<uint8_t>(d,d+len));rx.assign(wire.begin(),wire.end());return len;
  }
  void println(const char*s){out+=std::string(s)+"\r\n";}
  template<typename... Args> void printf(const char*s,Args...args){char b[512];std::snprintf(b,sizeof b,s,args...);out+=b;}
} inline Serial,Serial1;
constexpr unsigned LCD_CLK_SRC_DEFAULT=3,MALLOC_CAP_SPIRAM=1,MALLOC_CAP_8BIT=2,ESP_OK=0;
struct esp_lcd_rgb_panel_config_t {
  unsigned clk_src=0;struct {
    int pclk_hz=0,h_res=0,v_res=0,hsync_pulse_width=0,vsync_pulse_width=0,hsync_back_porch=0,vsync_back_porch=0,hsync_front_porch=0,vsync_front_porch=0;
    struct{int pclk_active_neg=0;}flags;
  }timings;
  int data_width=0,bits_per_pixel=0,num_fbs=0,bounce_buffer_size_px=0,dma_burst_size=0;
  struct{int fb_in_psram=0;}flags;
  int hsync_gpio_num,vsync_gpio_num,de_gpio_num,pclk_gpio_num,disp_gpio_num,data_gpio_nums[16];
};
using esp_lcd_panel_handle_t=int*;
inline unsigned esp_lcd_new_rgb_panel(const esp_lcd_rgb_panel_config_t* info,int** ptr){
  const int expect[]={14,38,18,17,10,39,0,45,48,47,21,1,2,42,41,40};
  assert(std::equal(expect,expect+16,info->data_gpio_nums));
  assert(info->timings.h_res==800&&info->timings.v_res==480&&info->data_width==16&&info->flags.fb_in_psram);
  *ptr=&bench::refresh;return ESP_OK;
}
inline int esp_lcd_panel_reset(int*){return ESP_OK;}
inline int esp_lcd_panel_init(int*){return ESP_OK;}
inline void* heap_caps_calloc(size_t n,size_t size,unsigned flags){
  assert(n==800*480&&size==2&&flags==3);
  static uint16_t frame[800*480];return frame;
}
inline int esp_lcd_panel_draw_bitmap(int* p,int x,int y,int width,int height,uint16_t* pixels){
  assert(p&&pixels&&!x&&!y&&width==800&&height==480);(*p)++;return 0;
}
struct Preferences{
  std::map<std::string,std::vector<uint8_t>> store;
  bool allow=true;
  bool begin(const char* name,bool ro){assert(std::string(name)=="cfield8"&&!ro);return allow;}
  bool isKey(const char* k){return store.count(k)>0;}
  size_t putBytes(const char* k,const void* data,size_t n){
    if(!allow)return 0;
    auto p=static_cast<const uint8_t*>(data);store[k].assign(p,p+n);return n;
  }
  size_t getBytesLength(const char* k){return isKey(k)?store[k].size():0;}
  size_t getBytes(const char* k,void* p,size_t n){
    if(!allow||getBytesLength(k)!=n)return 0;
    std::memcpy(p,store[k].data(),n);return n;
  }
  size_t putBool(const char*k,bool v){return putBytes(k,&v,1);}
  bool getBool(const char*k,bool v){return isKey(k)?bool(store[k].at(0)):v;}
  size_t putUChar(const char*k,uint8_t v){return putBytes(k,&v,1);}
  uint8_t getUChar(const char*k,uint8_t v){return isKey(k)?store[k].at(0):v;}
};
struct TestQueue {std::vector<uint8_t> content;bool full=false;};
using QueueHandle_t=TestQueue*;
constexpr int pdTRUE=1,pdPASS=1;
constexpr uint32_t portMAX_DELAY=UINT32_MAX;
inline uint32_t pdMS_TO_TICKS(uint32_t t){return t;}
namespace bench {
inline void (*task)(void*)=nullptr;
inline int steps=0;
inline std::array<TestQueue,2> queues;
inline int count=0;
}
inline QueueHandle_t xQueueCreate(int length,size_t bytes){
  assert(length==1&&bench::count<2);
  auto q=&bench::queues[bench::count++];q->content.resize(bytes);q->full=false;return q;
}
inline int xQueueOverwrite(QueueHandle_t q,const void* in){
  assert(q);std::memcpy(q->content.data(),in,q->content.size());q->full=true;return pdTRUE;
}
inline int xQueueReceive(QueueHandle_t q,void* out,uint32_t timeout){
  assert(q);
  if(timeout&&bench::steps--<=0)throw bench::Stop{};
  if(!q->full){if(timeout!=portMAX_DELAY)delay(timeout);return 0;}
  std::memcpy(out,q->content.data(),q->content.size());q->full=false;return pdTRUE;
}
inline int xTaskCreatePinnedToCore(void(*fn)(void*),const char*,int stack,void*,int,void*,int core){
  assert(core==0&&stack>=4096);bench::task=fn;return pdPASS;
}
