#pragma once
#include <stdint.h>
#include <stdio.h>
namespace field {
struct Stamp {
  int year=0,month=0,day=0,hour=0,minute=0,second=0;
  bool leap() const {return year%4==0 && (year%100!=0||year%400==0);}
  int maxDay(int m) const {
    static const int lengths[]={0,31,28,31,30,31,30,31,31,30,31,30,31};
    return m>=1 && m<=12 ? lengths[m]+(m==2 && leap()) : 0;
  }
  bool valid() const {
    return year>=2025 && year<=2099 && month>0 && month<13 && day>=1 && day<=maxDay(month)
      && hour>=0 && hour<=23 && minute>=0 && minute<60 && second>=0 && second<60;
  }
  int ordinal() const {int n=day;for(int m=1;m<month;m++)n+=maxDay(m);return n;}
  int key() const {return year*10000+month*100+day;}
  int weekDay() const {int y=year-1;return (y+y/4-y/100+y/400+ordinal())%7;}
  void print(char* dst,size_t size,bool seconds=false) const {
    if(!valid()){snprintf(dst,size,"Set clock");return;}
    snprintf(dst,size,seconds?"%04d-%02d-%02d %02d:%02d:%02d":"%04d-%02d-%02d %02d:%02d",
             year,month,day,hour,minute,second);
  }
};
inline uint8_t bcd(int n) {return uint8_t((n/10)*16+n%10);}
inline int unbcd(uint8_t v){return (v&15)>9 || (v>>4)>9 ? -1 : (v>>4)*10+(v&15);}
inline bool decodeRTC(const uint8_t* r,Stamp& t) {
  t=Stamp{};
  if(!r || (r[0]&0x80)) return false; // PCF85063A oscillator stop
  Stamp d={2000+unbcd(r[6]),unbcd(r[5]&0x1f),unbcd(r[3]&0x3f),unbcd(r[2]&0x3f),
           unbcd(r[1]&0x7f),unbcd(r[0]&0x7f)};
  if(!d.valid())return false;
  t=d;return true;
}
}
