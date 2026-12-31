// The storyboard provides copy. Each heading spans an interval of the action timeline.
void typography(){
 float a=phase,k=1;
 NSString *top=@"",*title=@"";
 P initial=kind?p(.58,.90,1):p(.98,.78,.54);
 P accent=colorFrom(@"accent",initial);
 for(NSArray *item in headings){
   float l=[item[0] floatValue],r=[item[1] floatValue];
   if(a<l||a>=r)continue;
   top=item[2];title=item[3];
   k=e(l,l+.13f,a)*(1-e(r-.13f,r,a));if(l==0)k=1-e(r-.17,r,a);
   if(item.count==6){
     float opacity=e(l+.23f,l+.7f,a)*(1-e(r-.48f,r-.06f,a));
     label(item[4],wideFrame?390:249,wideFrame?754:1208,wideFrame?30:35,wideFrame?254:320,@"PingFangSC-Semibold",p(.59,.86,1),opacity);
     label(item[5],wideFrame?762:768,wideFrame?754:1208,wideFrame?30:35,wideFrame?254:278,@"PingFangSC-Semibold",accent,opacity);
   }
   break;
 }
 if(!kind&&!look[@"accent"])accent=mixc(accent,p(.43,.95,1.),e(16.3,16.7,a));
 float x=wideFrame?1286:512;
 label(top,x,wideFrame?329:328,28,wideFrame?660:752,@"PingFangSC-Medium",accent,k,3);
 label(title,x,top.length?411:363,a<2?67:56,wideFrame?666:794,@"PingFangSC-Semibold",p(.978,.988,1.),k,1.75);
 NSString *s=lines[idx][@"text"];
 if([s hasSuffix:@"，"]||[s hasSuffix:@"。"])s=[s substringToIndex:s.length-1];
 label(s,wideFrame?1286:508,wideFrame?635:1418,49,wideFrame?678:806,@"PingFangSC-Semibold",colorFrom(@"ink",gray(1)),1,1.1);
}
