#pragma once
// Waveshare ESP32-S3-Touch-LCD-4.3B(-BOX), 800 x 480, N16R8.
// Arduino-ESP32 3.3.7 only. No third-party display or Modbus library required.
#include <Arduino.h>
#include <Wire.h>
#include <esp_lcd_panel_rgb.h>
#include <esp_lcd_panel_ops.h>
#include <esp_heap_caps.h>
#include "Clock.h"
#include "Probe.h"

namespace field {
namespace board {
static esp_lcd_panel_handle_t panel=nullptr;
static uint16_t* pixels=nullptr;
static uint8_t touchAddress=0;
static bool transfer(uint8_t addr,const uint8_t* out,size_t n,uint8_t* in=nullptr,size_t count=0) {
  Wire.beginTransmission(addr);
  Wire.write(out,n);
  if(Wire.endTransmission(count==0)!=0) return false;
  if(count==0) return true;
  if(!in || Wire.requestFrom(addr,count,true)!=count) return false;
  for(size_t i=0;i<count;++i)in[i]=(uint8_t)Wire.read();
  return true;
}
static bool io(uint8_t address,uint8_t v){return transfer(address,&v,1);}
static bool readRTC(Stamp& now){
  uint8_t start=0,r[11]{};
  if(!transfer(0x51,&start,1,r,11) || (r[0]&0x22)){now=Stamp{};return false;}
  return decodeRTC(r+4,now);
}
static bool setClock(Stamp t) {
  if(!t.valid())return false;
  uint8_t ctrl[2]={0,0};
  uint8_t raw[]={4,bcd(t.second),bcd(t.minute),bcd(t.hour),bcd(t.day),uint8_t(t.weekDay()),bcd(t.month),bcd(t.year-2000)};
  if(!transfer(0x51,ctrl,2) || !transfer(0x51,raw,sizeof(raw)))return false;
  Stamp check;
  return readRTC(check)&&check.key()==t.key()&&check.hour==t.hour&&check.minute==t.minute;
}
static bool begin(){
  if(!psramFound() || !Wire.begin(8,9,400000)) return false;
  Wire.setTimeOut(35);
  // CH422G all-output mode. LCD_RST=EXIO3, TP_RST=EXIO1, LCD_BL=EXIO2, SD_CS=EXIO4.
  if(!io(0x24,1) || !io(0x38,0xf3)) return false;
  delay(15);io(0x38,0xfb);delay(100);
  pinMode(4,OUTPUT);digitalWrite(4,LOW);delay(10);
  io(0x38,0xf9);delay(100);io(0x38,0xfb);delay(200);pinMode(4,INPUT);
  for(uint8_t a:{0x5d,0x14}){
    uint8_t reg[]={0x81,0x40},id[4]{};
    if(transfer(a,reg,2,id,4)){touchAddress=a;break;}
  }
  esp_lcd_rgb_panel_config_t cfg{};
  cfg.clk_src=LCD_CLK_SRC_DEFAULT;
  cfg.timings.pclk_hz=16000000;
  cfg.timings.h_res=800;cfg.timings.v_res=480;
  cfg.timings.hsync_pulse_width=cfg.timings.vsync_pulse_width=4;
  cfg.timings.hsync_back_porch=cfg.timings.vsync_back_porch=8;
  cfg.timings.hsync_front_porch=cfg.timings.vsync_front_porch=8;
  cfg.timings.flags.pclk_active_neg=1;
  cfg.data_width=16;cfg.bits_per_pixel=16;cfg.num_fbs=1;
  cfg.flags.fb_in_psram=1;cfg.bounce_buffer_size_px=800*10;cfg.dma_burst_size=64;
  cfg.hsync_gpio_num=46;cfg.vsync_gpio_num=3;cfg.de_gpio_num=5;cfg.pclk_gpio_num=7;cfg.disp_gpio_num=-1;
  const int pins[]={14,38,18,17,10,39,0,45,48,47,21,1,2,42,41,40};
  for(int i=0;i<16;i++)cfg.data_gpio_nums[i]=pins[i];
  if(esp_lcd_new_rgb_panel(&cfg,&panel)!=ESP_OK || !panel)return false;
  if(esp_lcd_panel_reset(panel)!=ESP_OK || esp_lcd_panel_init(panel)!=ESP_OK)return false;
  pixels=(uint16_t*)heap_caps_calloc(800*480,2,MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT);
  if(!pixels)return false;
  io(0x38,0xff);
  Serial1.begin(4800,SERIAL_8N1,43,44);
  return true;
}
static void present(){
  esp_lcd_panel_draw_bitmap(panel,0,0,800,480,pixels);
}
// GT911 returns a status byte and the first eight-byte point. Emit only on new press.
static bool tap(int& x,int& y) {
  static bool down=false;
  if(!touchAddress)return false;
  uint8_t cmd[]={0x81,0x4e,0},r[9]{};
  if(!transfer(touchAddress,cmd,2,r,9) || !(r[0]&0x80))return false;
  if(!transfer(touchAddress,cmd,3))return false;
  unsigned n=r[0]&15;
  bool fresh=!down && n==1;down=n>0;
  x=r[2]+(r[3]<<8);y=r[4]+(r[5]<<8);
  return fresh && x<800 && y<480;
}
static Fault request(const Request& q,uint16_t* words,size_t count) {
  // One query at a time. Frame timeout and a quiet interval between requests.
  uint8_t msg[32]{}; size_t n=0;
  delay(10);
  for(int i=0;i<128 && Serial1.available();i++)Serial1.read();
  Serial1.write(q.frame,sizeof(q.frame));Serial1.flush();
  uint32_t start=millis(),last=start;
  while(uint32_t(millis()-start)<400) {
    while(Serial1.available() && n<sizeof(msg)) {msg[n++]=(uint8_t)Serial1.read();last=millis();}
    if(n==sizeof(msg) || (n && uint32_t(millis()-last)>12))break;
    delay(1);
  }
  return response(q,msg,n,words,count);
}
static Fault autoComp(uint8_t id){
  uint16_t flag=0;
  Fault f=request(Request(id,0x60,1),&flag,1);
  return f==Fault::Good && flag ? Fault::Manual : f;
}
static Fault settings(Probe mode){
  if(hasPH(mode)){
    Fault f=autoComp(1);if(f!=Fault::Good)return f;
  }
  if(hasEC(mode)){
    uint8_t id=mode==Probe::Pair?2:1;
    uint16_t reg=mode==Probe::Combo?0x56:0x52;
    uint16_t r[4]{};
    Fault f=request(Request(id,reg,4),r,4);
    if(f!=Fault::Good)return f;
    double alpha=ieeeBigEndian(r[0],r[1]),k=ieeeBigEndian(r[2],r[3]);
    if(!std::isfinite(k)||k<0.5||k>1.5)return Fault::KFactor;
    if(!std::isfinite(alpha)||fabs(alpha-.02)>.0005)return Fault::Manual;
  }
  return Fault::Good;
}
static Fault one(Probe mode,uint8_t id,Water& w){
  uint16_t r[5]{};
  size_t len=mode==Probe::Combo?5:2;
  Fault f=request(Request(id,0,len),r,5);
  if(f==Fault::Good) f=decode(mode,r,len,w);
  return f;
}
static Fault sample(Probe mode,Water& w){
  w=Water{};
  if(mode!=Probe::Pair)return one(mode,1,w);
  Water a,b;
  Fault f=one(Probe::PH,1,a);
  if(f!=Fault::Good)return f;
  f=one(Probe::Conductivity,2,b);
  return f==Fault::Good ? combine(a,b,w) : f;
}
}
}
