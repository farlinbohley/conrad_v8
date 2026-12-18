#pragma once
#include <stdint.h>
#include <cstring>
#include <cstdio>
#include <cstdarg>
#include <algorithm>
#include "Type.h"
namespace field {
using Color=uint16_t;
constexpr Color rgb(uint32_t n){return Color(((n>>8)&0xf800)|((n>>5)&0x7e0)|((n>>3)&0x1f));}
constexpr Color Navy=rgb(0x102f3b),Sea=rgb(0x006d67),Paper=rgb(0xf0f5f5),White=rgb(0xffffff),
    Muted=rgb(0x486270),Sky=rgb(0xe4eef1),Mint=rgb(0xd8f3ed),Gold=rgb(0xf2bb66),
    Cream=rgb(0xffefda),Rust=rgb(0x874112),Cloud=rgb(0xabc4cc),Aqua=rgb(0x7ae1cf),Dim=rgb(0xd6e3e6);
struct Text {
  char text[128]{};
  explicit Text(const char* format,...){
    va_list argv;va_start(argv,format);vsnprintf(text,sizeof text,format,argv);va_end(argv);
  }
  operator const char*()const{return text;}
};
inline bool inside(int x,int y,int l,int t,int w,int h){return x>=l&&x<l+w&&y>=t&&y<t+h;}
class Screen {
  uint16_t* p;
  static inline Color mix(Color bg,Color fg,int a){
    if(a==15)return fg;
    int r=(((bg>>11)*(15-a)+(fg>>11)*a+7)/15);
    int g=((((bg>>5)&63)*(15-a)+((fg>>5)&63)*a+7)/15);
    int b=(((bg&31)*(15-a)+(fg&31)*a+7)/15);
    return uint16_t(r<<11|g<<5|b);
  }
  static const Glyph& glyph(Font type,char c){
    return letters[type*95+((c<32||c>126)?('?'-32):(c-32))];
  }
public:
  explicit Screen(uint16_t* pixels):p(pixels){}
  static int width(const char* s,Font font){
    int w=0;
    for(;*s;s++)w+=glyph(font,*s).advance;
    return w;
  }
  void rect(int x,int y,int w,int h,Color c,int r=0){
    int bottom=std::min(480,y+h);
    for(int j=std::max(0,y);j<bottom;j++){
      int d=std::max(0,r-std::min(j-y,y+h-1-j)),i=0;
      if(d>0)while(i<r && (r-i)*(r-i)+d*d>r*r)i++;
      int left=std::max(0,x+i),right=std::min(800,x+w-i);
      if(right>left)std::fill(p+j*800+left,p+j*800+right,c);
    }
  }
  void label(int x,int y,const char* s,Font type=Body,Color c=Navy,int limit=800){
#ifdef FIELD_LAYOUT_TEST
    if(x<0||x+width(s,type)>std::min(800,x+limit)||y<0||y>466)
      fprintf(stderr,"text bounds (%d,%d) width %d limit %d [%s]\n",x,y,width(s,type),limit,s);
#endif
    int end=x+limit;
    for(;*s;s++){
      const auto& g=glyph(type,*s);
      if(x+g.advance>end)break;
      for(int j=0;j<g.height;j++){
        int py=y+g.top+j;if(py<0||py>=480)continue;
        for(int i=0;i<g.width;i++){
          int px=x+g.left+i;if(px<0||px>=800)continue;
          int k=j*g.width+i;
          uint8_t v=ink[g.pos+k/2];
          int a=(k&1)?v&15:v>>4;
          if(a){uint16_t& bg=p[800*py+px];bg=mix(bg,c,a);}
        }
      }
      x+=g.advance;
    }
  }
  void right(int x,int y,const char* s,Font type=Body,Color c=Navy){
    label(x-width(s,type),y,s,type,c);
  }
  void center(int x,int y,const char* s,Font type=Body,Color c=Navy){
    label(x-width(s,type)/2,y,s,type,c);
  }
  void button(int x,int y,int w,int h,const char* s,Color bg=Sea,Color fg=White,Font type=Bold){
    rect(x,y,w,h,bg,10);
#ifdef FIELD_LAYOUT_TEST
    if(width(s,type)>w-12)fprintf(stderr,"button width %d > %d [%s]\n",width(s,type),w-12,s);
#endif
    center(x+w/2,y+h/2-(type==Title?9:8),s,type,fg);
  }
  void logo(){
    for(int i=0;i<34;i++){
      int y=20+(i<9?4-i/2:i<25?(i-9)/2:8-(i-25)/2);
      rect(21+i,y,3,4,Aqua);
      rect(21+i,y+10,3,4,White);
    }
  }
};
}
