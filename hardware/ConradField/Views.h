#pragma once
// 800 x 480. A source badge, labels, and separate pages keep playback distinct from live data.
namespace field {
inline void meterRow(Screen& s,int y,const Water& w,Probe mode){
  const char* names[]={"WATER TEMP","pH","EC AT 25 C"};
  const char* units[]={"C","pH","uS/cm"};
  const double values[]={w.temp,w.ph,w.ec};
  for(int k=0;k<3;k++){
    int x=20+k*257;
    bool used=k==0||(k==1?hasPH(mode):hasEC(mode));
    s.rect(x,y,246,103,White,12);
    s.label(x+16,y+13,names[k],Bold,Muted);
    Text b(k==1?"%.2f":"%.1f",values[k]);
    const char* v=used&&std::isfinite(values[k])?b.text:"--";
    s.label(x+15,y+44,v,Screen::width(v,Number)>151?Figure:Number,used?Navy:Cloud,167);
    s.right(x+229,y+60,used?units[k]:"off",Body,Muted);
  }
}
inline void tile(Screen& s,int x,int y,const char* top,const char* main,const char* detail,int w=372,int h=130){
  s.rect(x,y,w,h,White,12);
  s.label(x+18,y+13,top,Bold,Sea);
  s.right(x+w-17,y+12,">",Title,Sea);
  Font f=Screen::width(main,Headline)>w-34?Bold:Headline;
  s.label(x+18,y+41,main,f,Navy,w-33);
  s.label(x+18,y+h-36,detail,Note,Muted,w-32);
}
inline void App::draw(Screen& s)const{
  s.rect(0,0,800,480,Paper);
  s.rect(0,0,800,61,Navy);
  s.logo();s.label(69,18,"Conrad Field",Headline,White);
  const bool playback=view==View::Replay;
  bool modal=view==View::Pad||view==View::Location;
  const char* badge=playback?"REPLAY  /  US":view==View::Live?"LIVE  /  RS485":view==View::Check?"PROBE CHECK":view==View::Log?"SAVED LOG":"SETUP";
  s.rect(304,12,188,37,playback?Gold:Mint,18);s.center(398,22,badge,Bold,Navy);
  char time[24];now.print(time,sizeof time);
  if(playback)s.right(780,21,"Archived data",Bold,Gold);
  else s.right(780,21,time,Bold,now.valid()?White:Gold);
  if(!modal){
    s.rect(0,416,800,64,White);
    for(int k=0;k<5;k++){
      bool selected=int(view)==k;
      if(selected)s.rect(k*160,416,160,5,Sea);
      s.center(k*160+80,439,tabs[k],Title,selected?Sea:Muted);
    }
  }
  const Fault state=stable.state(current);
  Water clean;
  bool ready=stable.get(current,clean);
  if(view==View::Live){
    s.label(22,76,probeName(probe),Title,Navy);
    if(rain.usable(now))s.label(294,78,"Prior rain entered",Body,Sea);
    else s.label(294,78,"No rain data",Body,Muted);
    s.right(778,76,Text("%s  %u/5",faultText(state),stable.size()),Bold,ready?Sea:Rust);
    meterRow(s,110,ready?clean:lastStatus==Fault::Good?last:Water{},probe);
    const auto d=decision();
    s.rect(20,224,760,109,Navy,12);
    if(d.valid()){
      bool attention=d.score>=d.review();
      s.label(39,240,d.label(),Large,attention?Gold:White);
      s.right(760,242,Text("Score %.4f   /   cutoff %.3f",d.score,d.threshold()),Title,White);
      auto result=sensitivity(probe,now,clean,rain,place,d);
      if(result==Sensitivity::Changes)s.label(39,276,"Recheck probe. Sensor tolerances could change the result.",Bold,Gold);
      else if(result==Sensitivity::Edge)s.label(39,276,"Recheck probe. Near a measurement limit.",Bold,Gold);
      else s.label(39,276,Text("%s    |    %s    |    review %.3f",regionName(place.mode),d.name(),d.review()),Body,Aqua);
      s.label(39,302,"US research only. A low score cannot establish water safety.",Body,White);
    }else{
      const char* primary=!ready?faultText(state):!now.valid()?"Set local clock":"Readings only";
      s.label(39,239,primary,Large,ready?White:Gold);
      s.label(39,277,!ready?"Live values settle over five stable readings.":!now.valid()?"Open Setup to enter date and time before saving.":place.mode==Region::ReadOnly?"Select US research in Setup for a US field study.":"Review the clock, profile and station settings.",Body,Aqua);
      s.label(39,302,"This instrument does not measure bacteria or determine water safety.",Body,White);
    }
    s.button(20,346,129,56,"New",Dim,Navy);
    s.button(614,346,166,56,saved?"Saved":"Save",ready&&now.valid()&&!saved?Sea:Dim,ready&&now.valid()&&!saved?White:Muted);
    const Site* here=place.mode==Region::USSite?lookup(place.code):nullptr;
    Text tag("Local site %s   /   readings only",place.code);
    const char* mid=notice[0]?notice:here?here->name:place.mode==Region::USMap?"US research / entered location":place.mode==Region::US?"US research / no coordinates":place.code[0]?tag.text:"Readings only  /  offline";
    s.center(381,365,mid,Screen::width(mid,Body)>443?Note:Body,notice[0]?Rust:Muted);
  }else if(view==View::Check){
    s.label(21,77,probeName(probe),Title);
    s.right(779,78,faultText(state),Bold,ready?Sea:Rust);
    meterRow(s,110,last,probe);
    s.rect(20,224,760,108,White,12);
    s.label(38,240,"Unfiltered readings   /   read-only diagnostics",Title,Navy);
    const bool validComm=lastStatus==Fault::Good||lastStatus==Fault::Range;
    s.label(38,275,validComm?(hasEC(probe)?"K=1 and EC coefficient checked. Confirm EC25 with the supplier.":hasPH(probe)?"Automatic temperature mode checked.":"Check the temperature against a reference thermometer."):"Check 12 V power, RS485 A/B, device ID, model and 4800 8N1.",Body,validComm?Sea:Rust);
    s.label(38,302,probe==Probe::Pair?"Two probes require pH at ID 01 and EC at ID 02.":"Use separate manufacturer check standards. Follow the probe manual.",Body,Muted);
    s.label(21,364,notice[0]?notice:"Keep the display and connectors dry.",Body,Muted);
    s.button(602,343,178,59,"Recheck");
  }else if(view==View::Replay){
    const auto& a=examples[replay];
    Place us;us.mode=Region::USSite;snprintf(us.code,sizeof(us.code),"%s",a.code);
    const auto d=evaluate(Probe::Combo,a.t,a.w,a.rain,us);
    char date[25];a.t.print(date,sizeof(date));
    s.label(21,75,Text("%02d / %02d    USGS-%s",replay+1,exampleCount,a.code),Title);
    s.right(779,77,date,Bold,Muted);
    meterRow(s,108,a.w,Probe::Combo);
    s.rect(20,222,760,109,Navy,12);
    s.label(38,236,d.label(),Headline,Gold);
    s.right(761,239,Text("Score %.4f   /   cutoff %.3f",d.score,d.threshold()),Title,White);
    if(!d.valid()||fabs(a.expected-d.score)>.00001)s.label(38,278,"Replay mismatch. Check firmware.",Title,Gold);
    else if(!reveal){
      s.label(38,272,Text("Prior rain    %.1f  /  %.1f  /  %.1f  /  %.1f mm",a.rain.mm[0],a.rain.mm[1],a.rain.mm[2],a.rain.mm[3]),Body,Aqua);
      s.label(38,300,"Historical replay only. Cannot be saved as live data.",Body,White);
    }else{
      const bool high=a.lab>235,flag=d.score>=d.threshold();
      s.label(38,272,Text("Lab result   %.6g %s/100 mL     |     %s",a.lab,a.unit,high?(flag?"True alert":"Missed elevation"):(flag?"False alert":"True negative")),Bold,Aqua);
      s.label(38,300,"Standard cutoff evaluated against >235. Research benchmark only.",Body,White);
    }
    s.button(20,342,166,59,"Previous",Dim,Navy);
    s.button(198,342,404,59,reveal?"Hide lab result":"Reveal lab result");
    s.button(614,342,166,59,"Next",Dim,Navy);
  }else if(view==View::Log){
    s.label(21,77,Text("Device log    %d / %d",count,logCapacity),Title);
    s.right(779,78,"USB serial    /    EXPORT",Bold,Sea);
    if(count==0){
      s.center(400,179,"No readings saved yet",Headline);
      s.center(400,223,"Use Save in Live after the readings settle.",Body,Muted);
    }
    for(int i=0;i<4&&offset+i<count;i++){
      const auto& r=records[offset+i];
      int y=112+55*i;
      Text ph("%.2f",r.ph/100.),ec("%.1f",r.ec/10.);
      s.rect(20,y,760,50,White,8);
      s.label(32,y+16,Text("%.16s",r.timestamp),Bold);
      s.label(225,y+16,Text("%.1f C    pH %s    EC %s",r.temp/10.,r.ph==65535?"--":ph.text,r.ec==65535?"--":ec.text),Body,Muted);
      s.right(765,y+15,r.model<0&&r.site[0]?r.site:r.status(),Bold,r.model<0?Muted:Sea);
    }
    s.button(20,346,125,55,"Newer",Dim,Navy);
    s.center(400,357,"Most recent 32 live readings retained.",Body,Muted);
    s.center(400,379,"EC in uS/cm at 25 C.",Note,Muted);
    s.button(655,346,125,55,"Older",Dim,Navy);
  }else if(view==View::Setup){
    tile(s,20,87,"Probe profile",probeName(probe),"Tap to cycle through supported models.");
    tile(s,408,87,"Local date and time",time,"Enter local time on the 24-hour clock.");
    const auto site=place.mode==Region::USSite?lookup(place.code):nullptr;
    Text coords("%.5f N  /  %.5f W",place.lat,-place.lon);
    Text local("Local site %s  /  logging only",place.code);
    tile(s,20,230,"Location and use",regionName(place.mode),site?site->name:place.mode==Region::USMap?coords.text:place.code[0]?local.text:"Outside the US, use readings only.");
    bool use=rain.usable(now);
    Text prior("%.1f / %.1f / %.1f / %.1f",rain.mm[0],rain.mm[1],rain.mm[2],rain.mm[3]);
    tile(s,408,230,"Prior rainfall in mm",use?prior.text:"No rain data","1, 2, 3 and 7 days.");
    s.button(642,306,121,41,"Clear",Dim,Navy);
    s.label(22,378,notice[0]?notice:"Place and rain reset on reboot. US history ends in 2024.",Body,notice[0]?Rust:Muted);
    s.right(780,380,packed::buildId,Note,Muted);
  }else if(view==View::Location){
    s.label(20,78,"Where are you measuring?",Headline);
    s.label(20,110,"Choose a US option only for continental US freshwater research. No safety advice.",Body,Muted);
    tile(s,20,139,"ANY REGION","Readings only","Automatic probes and local logging.",370,104);
    tile(s,410,139,"US RESEARCH","No location","Use the meter and local time.",370,104);
    tile(s,20,257,"US RESEARCH","Saved station","Enter a listed station code.",370,104);
    tile(s,410,257,"US RESEARCH","Coordinates","Enter latitude N and longitude W.",370,104);
    s.button(20,383,370,60,"Local tag   /   readings only",Sea,White);
    s.button(410,383,370,60,"Cancel",Dim,Navy);
  }else{
    const char* prompts[]={"Local clock","US station code","US latitude N","US longitude W","Prior 1 day","Prior 2 days","Prior 3 days","Prior 7 days","Local site tag"};
    const char* desc[]={"YYYYMMDDhhmm, local 24-hour time","USGS digits or a six-digit device code","24 to 50 degrees north","66 to 125 degrees west, enter positive","Yesterday, in mm","Two full days ending yesterday","Three full days ending yesterday","Seven full days ending yesterday","1-8 digits for local records only"};
    int k=int(edit);
    s.label(25,92,prompts[k],Large);
    s.label(25,139,desc[k],Body,Muted);
    s.rect(24,184,370,70,White,12);
    s.label(39,205,value[0]?value:"_",Large,Navy,339);
    if(k==8)s.label(25,275,"Logs as L + digits. No US score.",Body,Muted);
    else if(k>=4){
      s.label(25,269,"Cumulative mm, excluding today.",Body,Muted);
      if(k>4)s.label(25,295,Text("Previous total   %.1f mm",pendingRain.mm[k-5]),Body,Sea);
    }else if(!k)s.label(25,275,"Example   202612231405",Body,Muted);
    else if(k==1)s.label(25,275,"Keep leading zeros. Check the site list.",Body,Muted);
    if(error[0])s.label(25,330,error,Bold,Rust);
    s.button(24,376,146,65,"Cancel",Dim,Navy,Title);
    s.button(184,376,210,65,k==2||(k>=4&&k<=6)?"Next":"Apply",Sea,White,Title);
    for(int i=0;i<12;i++){
      int x=425+i%3*118,y=84+i/3*90;
      Text a("%c","123456789.0<"[i]);
      const char* content=i==11?"Delete":(i==9&&(k==0||k==1||k==8))?"":a.text;
      s.button(x,y,108,80,content,i==11?Cream:White,i==11?Rust:Navy,Title);
    }
  }
}
}
