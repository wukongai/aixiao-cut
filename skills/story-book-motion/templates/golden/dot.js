function changeInk(tone){
 if(R===tone)return
 R=tone;city=layer(()=>drawCity(false));day=layer(()=>drawCity(true));bursts=rays()
}
const halftone=grain(787,1351,835)
function drawCity(morning){
 fill(morning?P:'#1c1d23')
 if(morning){
  rect(0,0,W,H,'#f7edcf')
  for(let j=0;j<42;j++)L(210,444,210+1490*cos(j*PI/21),444+1490*sin(j*PI/21),j%4?'#e6cead99':'#dfb9949c',3+j%6)
  dot(209,435,223,R)
 }else{
  for(let j=0;j<690;j++)dot(1080*rnd(j+37),694*rnd(j+416),.36+1.6*rnd(j+405),j%6?'#ada79577':'#fffbeb')
  dot(791,309,112,I);dot(835,291,102,'#1c1d23')
  for(let i=0;i<24;i++){
   let x=rnd(i+32)*W,y=70+rnd(i+638)*462
   put(x,y,i*.3,.8+rnd(i+420)*1.3);path('M-2 -8L1 -2L8 0L1 2L0 8L-2 2L-7 1L-2 -1Z',I);end()
  }
 }
 for(let i=0;i<28;i++){
  const x=i*47-33,y=508+201*rnd(i+557)
  rect(x,y,63,580,morning?'#aaab9e':'#363a40')
  if(i%4===0)L(x+50,y-76,x+50,y,morning?'#777672':'#525359',5)
  for(let j=0;j<15;j++)rect(x+8+j%3*16,y+17+floor(j/3)*33,9,17,morning?'#dedacb':j%7?'#515258':'#e9ddbaad')
 }
 for(let j=0;j<11;j++){
  let x=j*124-32,y=632+rnd(j+218)*188
  rect(x,y,154,519,morning?'#464849':'#14161a',B,5)
  rect(x+9,y-22,48,24,B)
  for(let i=0;i<5;i++){
   for(let m=0;m<4;m++)rect(x+11+m*33,y+19+i*47,17,29,
    morning?'#8e9188':rnd(i*13+m+j)>.78?(j%3?'#fbebc9bb':R):'#282c31')
  }
 }
 rect(0,862,W,205,B)
 for(let x of [76,996]){
  put(x,0)
  rect(-11,0,24,908,B)
  L(16,0,16,915,grey,2);end()
 }
 rect(0,880,W,12,'#646560')
 for(let i=0;i<9;i++){
  let x=45+i*17
  L(x,15,x+188,513,morning?'#fffdf56b':'#f9f9ed0c',i%3===0?9:3)
 }
}
let city=layer(()=>drawCity(false)),day=layer(()=>drawCity(true))
const rays=()=>layer(()=>{
 put(530,666)
 for(let i=0;i<189;i++){
  let a=rnd(26+i)*tau,v=390+rnd(i+935)*380
  put(0,0,a);path('M'+v+' 0 L1400 '+(-1-15*rnd(i+981))+' L1400 '+(3+17*rnd(i+41))+'Z',i%8?'#f7f1dfee':R);end()
 }
 end()
})
let bursts=rays()
function phone(t,x,y,a,k=1){
 put(x,y,a,k)
 const p=band(t,1.16,4.47,.41)+s(t,10.6,11.03)
 halo(0,-22,245,'250,241,197',.10+.23*p)
 rect(-74,-142,148,276,'#14151a',I,6,22)
 rect(-64,-131,128,251,null,'#595859',2,16)
 rect(-55,-121,52,64,'#37393b','#756f66',2,12)
 for(let m of [-99,-75])dot(-39,m,9,K,'#c6c6bf',2.3)
 dot(-17,-92,5,P)
 L(-50,103,53,1,'#424648',2.3);L(-39,104,40,26,'#73736e',1.5)
 // Fingers turn over the phone edge during a scroll.
 path('M-24 128 L-87 128 Q-122 95 -121 53L-112 -7 Q-107 -25 -89 -17 Q-76 -12 -80 3 L-81 37 L-50 106Z',I,B,6)
 for(let i=0;i<3;i++){
  put(-96+i*2,47+i*29,.07*i-.08)
  rect(0,-13,71-7*i,31,I,B,4.65,13);L(42-i*4,0,51-i*4,0,'#816c5c',2);end()
 }
 let scroll=band(t,4.77,7.56,.19),fl=s(t,4.7,7.5),z=64*scroll*sin(fl*47.9)
 put(75,36+z,-.3+scroll*.27)
 path('M-6 46Q-16 19 -27 -33 Q-19 -52 -5 -36 Q14 -21 22 0L21 62L-10 65Z',I,B,5);line('M-22 -20Q-15 -11 -8 -12',grey,2);end()
 if(p>.04){put();fade(p);for(let i=0;i<3;i++){
  let an=-2.32+i*.51;L(111*cos(an),-113+80*sin(an),171*cos(an),-113+165*sin(an),R,7)
 }end()}
 end()
}
function model(t,fear,sink,relief){
 let x=566+fear*6*sin(45*t),y=717+sink*135+6*sin(t*2.6),write=band(t,7.18,10.36,.23),w=write*sin(t*21)
 put(x,y+106)
 const coat='M-132 28 Q-162 33 -206 77Q-239 96 -278 270 L-297 533L293 510 L246 118 Q212 63 151 46 L115 -61 L-98 -62Z'
 path(coat,'#dbd8ca',B,8)
 const mid='M-136 -35 Q-113 12 19 19 Q113 7 128 -28L150 84Q37 173 -170 75Z'
 path(mid,I,B,7)
 for(let i=-6;i<7;i++){let x=i*20;L(x,30-.0019*x*x,x+4,102-.0018*x*x,B,3)}
 path('M-130 101L-213 163 L-160 222 L-203 272L-142 514H156L167 228L217 174L125 96Q41 164 -130 101Z',I,B,6)
 for(let j=0;j<5;j++){let yy=179+j*56
  line('M-173 '+yy+' Q-41 '+(yy+63)+' 160 '+(yy+7),B,23)}
 end()
 desk(t)
 delivery(t)
 face(x,y,-.12+.089*sin(.9*t)+.17*write+.054*fear*sin(18*t),t,fear,relief,1.08)
 let handX=205-21*write+4*sin(6*t)+38*relief,handY=978+sink*75+178*write-160*relief+12*sin(t*2)
 const px=handX-8,py=handY+85
 // Braced forearm, from the elbow planted on the desk to the phone.
 const arm='M437 '+(y+171)+'Q375 '+(y+129)+' 336 '+(y+220)+'L306 1081Q293 1083 '+(px+52)+' '+(py-17)+'L'+(px-61)+' '+(py-6)+'Q95 1269 236 1286Q389 1327 430 1110Z'
 path(arm,I,B,9)
 path('M'+(px-73)+' '+py+'q55 44 123 15',null,K,6)
 path('M'+(px-63)+' '+(py+16)+'q35 39 105 21',null,K,4.8)
 const sd='M153 1165Q269 1280 368 1162L425 1051Q406 1332 290 1284Q179 1260 153 1165Z'
 path(sd,'#afafa5');screen(sd)
 for(let i=0;i<5;i++)L(263+i*14,1188,265+i*17,1215,grey,3.1)
 line('M302 1114 Q300 1162 357 1190',B,5.4)
 phone(t,handX,handY,-.24+.18*fear+relief*.25,1.01)
 let hx=709-98*write+32*w+36*write*sin(3.8*t),hy=1210-52*write+13*write*sin(14*t)-42*relief
 path('M744 '+(y+171)+' Q871 '+(y+153)+' 910 1122 Q1008 1287 902 1309 L'+(hx-7)+' '+(hy+53)+' L'+(hx+29)+' '+(hy-80)+'L833 1140Q811 '+(y+249)+' 775 '+(y+257),I,B,9)
 const shadow='M944 1185 Q942 1323 789 1245L832 1300Q994 1366 944 1185Z';path(shadow,G);hatch(shadow,10,B,2.22,.48)
 nib(891,1168,847,1120,9.1,B);nib(899,1184,878,1133,6,B)
 put(hx,hy,-.11+write*.19)
 path('M62 -49Q22 -72 -22 -47 L-74 -8 Q-87 13 -65 16 L-35 4L-2 43L37 43L76 19Z',I,B,6)
 for(let j=0;j<3;j++){
  put(6+17*j,13+j*8,.11)
  rect(-44,-17,67,30,I,B,4.3,14);end()
 }
 if(write>.02){put(-29,7,.39-.05*sin(t*11));fade(write)
  rect(-9,-210,18,278,R,B,3,2);path('M-9 68L0 97L9 68Z',P,B,3);path('M-4 87L0 97L4 87Z',K);rect(-9,-205,18,18,I,B,2)
  end()}
 path('M-2 -58 Q-23 -48 -46 -41Q-65 -24 -54 -16 Q-32 -9 -5 -23L22 -24',I,B,5);end()
}


// Graphical language for the incoming punctuation, the unwritten letters, and the reply.
function ringMark(x,y,r,t,hold=false){
 if(ART.symbol==='clock'){
  put(x,y,-.07*sin(3*t),max(.02,r/165))
  dot(0,0,168,I,K,10);dot(0,0,154,R,K,6);dot(0,0,130,I,K,6)
  for(let i=0;i<12;i++){put(0,0,i*PI/6);L(0,-120,0,i%3?-105:-92,K,i%3?5:11);end()}
  put(0,0,t*.75);L(0,20,0,-70,K,13);end()
  put(0,0,t*4.6);L(0,21,0,-102,R,9);end()
  dot(0,0,10,K);end()
  return
 }
 put(x,y,hold?0:.05*sin(5*t));dot(0,0,r+3,'#f0ecd9',K,6)
 dot(0,0,r,R,B,3.5)
 dot(0,0,r*.56,hold?I:'#181a1b',K,4)
 if(r>80){
  put();c.beginPath();c.arc(0,0,r*.95,0,tau);c.arc(0,0,.59*r,tau,0,true);c.clip()
  for(let i=0;i<88;i++)L(-261+i*8,34,-316+i*8,243,'#570e0fc4',2.36)
  for(let i=0;i<22;i++){
   let phi=i*.31;put(0,0,phi);nib(0,-r+2,40+24*rnd(i+8),-r+12,3,'#fc7565bf',i);end()
  }
  end()
 }
 end()
}
function dialog(t){
 let u=band(t,1.38,3.59,.23),letter=s(t,2.27,2.72),lift=out(ramp(t,1.38,1.96))
 if(u>0){
  put(350,406-99*lift,-.08,.53+.47*lift);fade(u)
  path('M-197 -132H175Q249 -125 252 -54L256 65Q252 132 183 137L-82 139L-192 233L-162 141Q-251 136 -251 70L-251 -55Q-254 -123 -197 -132Z',I,B,9)
  if(letter<1){put();fade(1-letter);for(let j=0;j<3;j++)dot(-65+j*65,8+8*cos(t*7-j),10,B);end()}
  end()
 }
 if(t<2.27||t>=11.94)return
 let p=s(t,3.30,4.40),r=(43+155*p)*(1-.97*s(t,10.39,11.85))
 let x=350+206*p+240*s(t,10.39,11.85),y=306+10*p+71*band(t,4.05,10.63,.31)-251*s(t,10.45,11.84)-98*bump((t-3.23)/.85)
 put();fade(letter*(1-s(t,11.70,11.94)));ringMark(x,y,r,t,p<.55);end()
 if(t>3.58&&t<4.95){
  for(let i=0;i<23;i++){
   let p2=ramp(t,3.58+i*.018,4.37+i*.018)
   put(x,y,.274*i)
   fade(bump(p2))
   slash(r+19+69*p2,0,0,75+76*rnd(i+51),8,i%4===0?R:I)
   end()
  }
 }
}
function stream(t){
 let op=band(t,4.5,7.79,.4)
 if(op<.001)return
 for(let side of [-1,1]){
  put(530+side*369,485,-.16*side);fade(op)
  for(let i=0;i<6;i++){
   const rate=ramp(t,4.49,7.49)
   let y=(i+1)*145-870*fract(rate*1.33333)-50
   put(0,y,.01,.95,.90);fade(band(y,-430,622,137))
   rect(-155,-59,310,108,i%2?P:'#494b50',B,5,22)
   dot(-119,-13,21,i%2?K:P)
   for(let j=0;j<3;j++)rect(-77,-32+j*27,150+rnd(j*7+i)*68,7,i%2?'#585652':I)
   end()
  }
  end()
 }
}
function paper(x,y,a,z,amount,i,stamped=false){
 put(x,y,a,z)
 rect(-148,-123,296,246,I,B,6,2)
 path('M92 -118L92 -62L146 -62Z','#cbc9b9',B,4)
 if(amount>.05){
  put();c.beginPath();c.rect(-118,-96,230*min(1,amount*2.3),59);c.clip()
  text(-114,-62,ART.note,47,B,fontInk,800,'left');end()
 }
 for(let j=0;j<4;j++){
  let p=q((amount-.37)*6-j*.75)
  if(p>0){
   for(let m=0;m<14*p;m++){let l=-107+m*14+3*rnd(m+31),y=-14+j*28
    nib(l,y,l+12+(j%3)*3,y-6*sin(m*4.1+j*3),5.4,B)}
  }
 }
 if(stamped){
  put(76,47,.23);rect(-44,-38,88,74,I,R,5,4);text(0,3,['一','二','三'][i],54,R,fontInk);end()
 }
 end()
}
function desk(t){
 // Perspective edges and grain remain stationary while the character bends at the waist.
 path('M0 1194L1080 1172V1980H0Z','#292b2c',I,7)
 path('M0 1197L1080 1176L1080 1548L0 1678Z','#373838')
 for(let j=0;j<145;j++){
  let x=1330*rnd(j+4)-120,y=1203+726*rnd(j+11)
  L(x,y,x+130*rnd(j+610),y-20*rnd(j+83),j%6?B:'#78776e',1+3*rnd(j+39))
 }
 // Cropped notebook and mechanical pencil in the foreground.
 put(718,1790,-.18)
 rect(-337,-140,687,514,'#17191a','#0c0d10',12,19)
 rect(-336,-156,678,515,'#d9d5c3',K,8,15)
 for(let i=0;i<13;i++)L(-287,-64+i*39,303,-64+i*39,'#8a8b83',2)
 L(-240,-148,-240,345,'#bb5545',2)
 for(let j=0;j<16;j++){
  let x=-301+j*39;dot(x,-128,8,B);rect(x-5,-187,10,61,G,B,4,4)
 }
 for(let i=0;i<3;i++)for(let j=0;j<16-i*4;j++){
  nib(-191+j*22,-84+i*39,-175+j*22,-80+i*39-13*rnd(j*7+i),4.3,grey)
 }
 put(213,-84,.31);rect(-12,-81,24,432,R,B,4,3);rect(-13,-68,26,24,I,K,3);L(4,-38,4,327,'#9d2d25',3);end()
 end()
 // A mug, its spoon and curling steam.
 put(118,1452,-.07)
 path('M63 -30Q138 -54 126 16Q112 58 61 44',null,I,17)
 path('M-72 -69Q-52 74 -45 78Q0 100 47 77L74 -71Z',G,B,5.2)
 ellipse(0,-70,74,19,0,I,K,6);ellipse(0,-66,57,10,0,K)
 line('M-12 -63L-37 -172',B,8);L(-32,-171,-8,-65,G,2)
 for(let i=0;i<3;i++){
  let u=fract(.30*t+i*.35)
  put(i*16-15,-89-70*u);fade(bump(u)*.58)
  line('M0 0q-15 -18 1 -29q15 -12 1 -31',I,2.3);end()
 }
 end()
}
function delivery(t){
 if(t<7||t>11.34)return
 for(let i=0;i<3;i++){
  let start=7.11+i*.858,u=ramp(t,start,start+.62),v=s(t,start+.52,start+.97)
  let a=(i-1)*.17,px=508+(i-1)*304*v,py=1247-121*bump(v)+76*v
  if(t>start){
   put();fade(s(t,start,start+.13)*(1-s(t,10.38+i*.11,10.87+i*.16)))
   paper(px,py-.8+613*s(t,10.38+i*.11,10.87+i*.16),a*v,.65+.29*v,u,i,v>.6)
   end()
  }
 }
}
function notice(t){
 const v=band(t,10.69,14.83,.27)
 if(v<=0)return
 let p=out(ramp(t,11.54,12.37))
 put(387,299,-.08+.06*p,.85+.15*p);fade(v)
 if(p<.92){
  put();fade(1-p)
  for(let i=0;i<3;i++){put(0,0,i*.27-.67);slash(-136,-34+i*43,PI-.16,126,18,R);end()}
  end()
 }
 if(p>.02){
  put(0,0,0,p);rect(-240,-125,480,250,B,I,7,29)
  rect(-219,-105,438,210,'#34353a',null,0,13)
  for(let i=0;i<40;i++){let x=-210+rnd(739+i)*409
   L(x,89,x+11,-88,'#1e1f2470',3)}
  if(ART.ending==='bowls'){
   rect(-102,-78,204,156,I,K,5,8)
   dot(48,-34,21,R)
   path('M-88 56 L-28 -44 L19 17 L46 -4 L88 56 Z',K)
  }else if(ART.ending==='letter'){
   rect(-129,-73,258,146,I,K,5,7)
   line('M-124 -68 L0 30 L124 -68',K,7);dot(0,20,25,R)
  }else{
   dot(0,0,66,I);path('M-17 -31L31 0L-17 31Z',B)
   L(-193,84,191,84,G,4);L(-193,84,-193+312*s(t,12.6,14.93),84,R,6)
   dot(-193+312*s(t,12.6,14.93),84,8,R)
  }
  end()
 }
 end()
}
function tail(t){
 let x=838+86*sin(t*3.32),y=543+72*cos(t*3.32)
 let d='M788 1145 Q1143 1032 942 737 Q'+x+' '+(y+56)+' '+(x+43)+' '+(y-68)
 line(d,K,92);line(d,I,73);line(d,'#303137',58)
 for(let i=0;i<5;i++){
  const u=.16+i*.14,w=1-u,xx=w**3*788+3*w*w*u*1143+3*w*u*u*942+u**3*918
  let yy=w**3*1145+3*w*w*u*1032+3*w*u*u*737+u**3*683
  put(xx,yy,(i-2.5)*-.26);L(-31,0,26,0,K,21);end()
 }
}
function feline(t){
 const press=band(t,15.31,16.02,.24)+band(t,17.32,18.05,.25)+band(t,18.71,19.48,.28)
 const x=511+11*sin(t*2.25),y=729+36*press+12*cos(t*3.21)
 // Forepaws stay firmly planted on the table except for the typing paw.
 tail(t)
 path('M166 1120Q132 656 534 735Q912 636 903 1154L197 1160Z',I,B,9)
 path('M685 842Q887 895 861 1167L665 1163Z','#4a4b50',B,7)
 put(x,y,.095*cos(t*2.7)+.12*press)
 for(let sgn of [-1,1]){
  put(sgn*190,-109,sgn*(.12*sin(t*4+sgn)+.06),sgn,1)
  path('M-142 -48Q17 -207 125 -229Q145 -102 104 84Z',K,I,10)
  path('M-56 -39Q52 -157 99 -175Q112 -98 83 15Z',R,I,4)
  for(let i=0;i<5;i++){nib(-9+i*13,-31,60+i*7,-131,3,B)}
  end()
 }
 const head='M-270 -75Q-189 -233 8 -214Q227 -212 290 -47L321 -8L295 0L338 47L307 40Q319 102 241 148Q171 215 -7 211Q-204 210 -288 106L-331 62L-303 52L-345 1L-310 -3Z'
 path(head,I,K,11)
 put();c.clip(new Path2D(head))
 path('M-351 -97Q-264 -312 47 -231L52 -194Q-56 -156 -50 -51Q-46 56 -176 86Q-238 97 -344 52Z','#282a30')
 for(let j=0;j<7;j++)nib(8+j*39,-227,15+j*27,-86-11*(j%2),31,K)
 for(let i=0;i<5;i++){nib(190+i*9,-57+i*32,295,-108+i*43,17,'#45444a')}
 for(let j=0;j<26;j++)nib(-277+13*j,-121,-96+j*8,-167,1.5,'#8e9691')
 end()
 let blink=bump((t-16.4)/.21)+bump((t-19.47)/.20)
 for(let side of [-1,1]){
  put(side*134,-13,0,1,1-.96*blink)
  ellipse(0,0,60,68,0,I,K,8)
  ellipse(-7*side,17,24-6*press,45,0,B)
  dot(-11*side,1,8,I);end()
  for(let i=0;i<3;i++){
   let u=i*21+59
   path('M'+(side*155)+' '+u+'q'+(side*124)+' '+(i*31-52)+' '+(side*253)+' '+(i*49-57),null,B,6.4)
   path('M'+(side*234)+' '+(u+1)+'q'+(side*83)+' '+(i*21-48)+' '+(side*177)+' '+(i*29-35),null,I,3.7)
   dot(side*(91+i%2*21),64+17*i,3.5,K)
  }
 }
 path('M-34 52 Q1 39 34 52Q34 69 0 85Q-33 67 -34 52Z',R,K,6)
 line('M0 86C-4 141 -68 141 -77 110M0 86C4 141 66 141 72 110',K,7)
 if(t>18.22){
  put();fade(s(t,18.22,18.6));path('M-17 117 Q-19 164 1 167Q24 167 23 117Q1 106 -17 117Z',R,B,4.3);end()
 }
 end()
 const yy=y+206
 path('M302 '+(yy-52)+' Q525 '+(yy+153)+' 755 '+(yy-41)+'L747 '+(yy+10)+'Q511 '+(yy+190)+' 298 '+(yy-2)+'Z',R,K,6)
 dot(535,yy+92,29,'#ebbe6b',K,6);dot(534,yy+101,6,B);L(534,yy+99,534,yy+120,B,4)
 rect(688,1057,184,128,I,K,8,66);for(let i=0;i<2;i++)line('M'+(746+i*51)+' 1180q-8 -32 4 -53',B,5.8)
 // Phone keyboard in perspective, with an actual period key.
 path('M118 1438L226 1112L790 1115L911 1446L898 1470H126Z',B,I,6)
 path('M144 1417L246 1134L782 1134L873 1417Z','#363942',K,4)
 for(let j=0;j<3;j++)for(let i=0;i<9;i++){
  let w=51+j*3,l=248-j*28+i*(w+9)
  rect(l,1148+55*j,w,44,I,B,2.7,7)
  L(l+w*.4,1162+j*55,l+w*.62,1177+j*55,'#838477',3)
 }
 rect(348,1321,304,64,I,null,0,8)
 rect(206,1320,121,64,press>.67?R:I,K,4,9)
 dot(265,1352,16,press>.67?I:B);dot(265,1352,7,press>.67?R:I)
 let tx=262+21*sin(t*2.73)*(1-press),ty=1108+176*press
 const sleeve='M220 899Q212 933 '+(tx-68)+' '+(ty-97)+' L'+(tx+80)+' '+(ty-105)+'Q327 971 347 953Z'
 path(sleeve,'#313339',B,6);line('M228 950Q276 990 335 972',K,16)

 put(tx,ty,-.065)
 path('M-72 -117Q-112 -36 -99 28 Q-94 79 -60 78Q-29 115 9 85Q54 95 87 45Q110 -3 72 -124L52 -133L-65 -135Z',I,B,8)
 path('M-68 -140Q-6 -114 62 -143 L75 -117L-72 -117Z','#393a3e')
 line('M-65 -107Q0 -73 69 -104',K,17)
 line('M-55 79Q-64 54 -46 30M9 85Q4 57 22 35',K,6.3)
 end()
 if(press>.05){
  put(260,1354);fade(press)
  for(let a of [2.72,3.17,3.69,.21,-.18]){put(0,0,a);slash(76,0,0,88,22,R);end()}
  end()
 }
}
function catVideo(t){
 fill('#1f2025')
 for(let i=0;i<108;i++)L(i*14-242,1920,i*14+70,0,i%5?'#26272c':'#3a3938',4)
 rect(0,0,W,981,grad(0,0,W,833,'#80817a','#f8ecd0','#ece2ca'))
 for(let i=0;i<50;i++){
  let x=289+32*i
  L(x,0,x-702,927,'#fff7e75e',11)
 }
 rect(-2,985,1084,525,'#444549');L(0,982,1080,982,K,13);L(0,994,1080,994,I,4)
 put(0,-106);feline(t);end()
 // A red playback position advances as the sender repeats the keystroke.
 L(144,1580,948,1580,'#7a7978',7)
 L(144,1580,144+804*ramp(t,14.5,20),1580,R,8)
 dot(144+804*ramp(t,14.5,20),1580,13,R,I,3)
 path('M510 1650L510 1730L572 1690Z',I)
 path('M360 1666L360 1714L323 1690Z M370 1666L378 1666L378 1714L370 1714Z',I)
 path('M706 1666L706 1714L743 1690Z M754 1666L762 1666L762 1714L754 1714Z',I)
 let u=s(t,15.21,15.78),w=s(t,17.29,17.82),v=s(t,18.74,19.23)
 put(520,213,-.049,.71+.11*u)
 path('M-198 -83 H180 Q242 -83 242 -20V29Q242 92 179 92H-92L-167 153L-158 91H-191Q-242 91 -242 33V-27Q-242 -83 -198 -83Z',I,K,8)
 for(let i=0;i<3;i++){let p=[u,w,v][i];if(p>.03)ringMark(-119+i*119,3,33*(p+.53*bump(p)),t,true)}
 if(u<.94){dot(-142,2,12,B);dot(-91,2,12,B);dot(-40,2,12,B)}
 end()
}
function hearth(t){
 fill(I)
 rect(0,0,W,978,grad(0,0,880,900,'#494b51','#e0dbcb','#fef4de'))
 put(-50,-8,-.075)
 for(let j=0;j<5;j++)rect(307*j,0,24,1110,K)
 rect(0,581,1240,27,K)
 for(let i=0;i<76;i++)L(i*32,987,i*32-620,-15,'#fff3cd68',8)
 end()
 for(let i=0;i<63;i++){
  let x=rnd(i+712)*W,y=900*fract(rnd(i)+t*.048)
  dot(x,y,1+4*rnd(431+i),'#fff9e2be')
 }
 // The opening curtain and the slatted window share one direction of light.
 path('M0 0 H275 Q135 506 60 814 L201 962 H0Z',I,K,7)
 for(let i=0;i<6;i++)line('M'+(40+36*i)+' 0 Q'+(16+21*i)+' 560 47 790',B,5)
 rect(0,955,W,965,'#282a30');L(0,956,W,956,K,12);L(0,968,W,968,I,3)
 for(let i=0;i<40;i++){
  let y=988+29*i
  L(27*rnd(i)-10,y,1092,y+5*sin(i),'#545258',2.5)
 }
 for(let i=0;i<5;i++)path('M'+(612+i*136)+' 971 l65 0 -451 670 -109 0Z','#fbf0d122')
}
function porridge(x,y,k,t,idx){
 put(x,y,0,k)
 ellipse(36,13,244,53,-.01,'#0c0b10')
 for(let i=0;i<2;i++){
  let x=-153+i*18
  L(x,46,x+384,113+13*i,K,18)
  L(x,46,x+384,113+13*i,I,10)
  L(x+284,96+10*i,x+384,113+13*i,R,10)
 }
 rect(-71,-36,142,43,I,K,9,14)
 path('M-213 -170Q-186 -13 0 -15Q180 -13 213 -170Z',I,K,9)
 path('M-196 -146Q-160 -36 -27 -25Q-88 -66 -136 -148Z','#b0aca1')
 line('M-192 -122Q0 -35 192 -122',R,10)
 line('M-180 -102Q0 -20 180 -102',R,3)
 ellipse(0,-171,213,65,0,I,K,8)
 ellipse(0,-170,188,49,0,'#dbd5be',K,4)
 for(let j=0;j<61;j++){
  let a=j*.835,u=sqrt(rnd(j+idx*2))
  ellipse(169*u*cos(a),-169+u*39*sin(a),7,3.8,a,I,'#aaa99c',.86)
 }
 for(let j=0;j<3;j++)ellipse(52*cos(j*2.2),-166+17*sin(j*2.2),13,9,-.4+j*.4,R,K,2.5)
 for(let j=0;j<4;j++){
  let phase=t*.36+j*.23+idx*.4
  put(62*j-97,-185)
  for(let i=0;i<42;i++){
   let u=i/42, z=phase*7
   let f=v=>(12+11*v)*sin(z-7*v)+23*sin(-8*v-z*.6)
   let h=260+65*sin(phase*2)
   L(f(u),-h*u,f(u+.024),-h*(u+.024),'rgba(255,253,231,'+(.59*bump(u))+')',4+9*u)
  }
  end()
 }
 end()
}
function answer(t){
 hearth(t)
 const reveal=out(ramp(t,14.58,15.72)),u=s(t,15.63,17.5)
 if(ART.ending==='bowls'){
  porridge(325+46*(1-reveal),1014,.81,t,0)
  porridge(710-26*u,1210-28*u,1,t,1)
 } else {
  put(531,985+76*(1-reveal),-.071,.88+.12*reveal)
  rect(-335,-216,670,438,I,K,9,10)
  line('M-330 -203L0 76L329 -203 M-329 212L-76 18M328 211L74 18',K,7)
  dot(0,53,52,R,K,7)
  path('M0 76 Q-49 48 -21 30 Q-10 26 0 39 Q33 14 29 49Z',I)
  end()
 }
 put(536,485-48*reveal,-.048,.68+.32*reveal);fade(reveal)
 path('M-220 -99 H202 Q293 -98 293 -35V29 Q293 108 219 108 H-105 L-192 183 L-186 108 H-218 Q-294 110 -294 36 V-30 Q-294 -98 -220 -99Z',I,K,9)
 if(t<15.7){for(let i=0;i<3;i++)dot((i-1)*55,6*cos(t*8+i),11,K)}
 else {
  const n=Array.from(ART.reply)
  for(let j=0;j<n.length;j++){
   const k=out(ramp(t,15.7+.17*j,16.02+.17*j))
   put((j-(n.length-1)/2)*min(91,474/n.length),18*(1-k),0,.79+.21*k)
   fade(k);text(0,0,n[j],min(82,444/n.length),j===n.length-1?R:K,fontBlack,900);end()
  }
 }
 end()
}
function scene(t){
 if(t<14.53){
  let fear=s(t,2.44,4.32)*(1-s(t,10.43,11.46)),sink=s(t,4.06,4.43)*(1-s(t,10.4,11.49))
  let relief=s(t,11.17,12.3)
  paste(city);paste(day,0,0,s(t,10.32,11.41));paste(bursts,0,0,fear*(.69+.18*cos(t*6)))
  stream(t);model(t,fear,sink,relief)
  dialog(t);notice(t)
 }else if(ART.ending==='cat')catVideo(t)
 else answer(t)
 if(t>=14.28&&t<14.87){
  let a=s(t,14.25,14.81)
  put(540,940,-.29);rect(-3400+4430*a,-1450,2370,2900,R);rect(-3410+4430*a,-1450,64,2900,I);end()
 }
 texture(halftone,'overlay',.16)
}
