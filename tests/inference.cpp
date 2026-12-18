#include "Model.h"
#include <cstdio>
using namespace field;
int main(){
  int yr,mo,day,h,m,s,rain; double t,p,c,a,b,f,g,lat,lon; char code[64];
  while(scanf("%d %d %d %d %d %d %lf %lf %lf %d %lf %lf %lf %lf %lf %lf %63s",
      &yr,&mo,&day,&h,&m,&s,&t,&p,&c,&rain,&a,&b,&f,&g,&lat,&lon,code)==17){
    const Stamp dt{yr,mo,day,h,m,s};
    const Water w{t,p,c};
    const Rain r{rain?dt.key():0,{a,b,f,g}};
    float raw[featureCount],st[featureCount];
    features(raw,dt,w,r,lat,lon,nullptr);
    features(st,dt,w,r,lat,lon,lookup(code));
    for(int i=0;i<packed::headCount;i++)printf(i==packed::headCount-1?"%.16g\n":"%.16g ",infer(i,i>=10?st:raw));
  }
}
