// Rice paper, pigments and distant mountains are drawn once on transparent plates.
const inkBlue='#183b43',inkBlack='#0d2128',oldGold='#a77936',snow='#fffdf1'
let red=style.accent
function changeInk(tone){if(red!==tone){red=tone;terrain=mountains();pond=reflection()}}
const grainMap=grain(968,1640),base=layer(()=>{
 fill(grad(0,0,0,H,'#e3d9c4','#f7efdf','#f3ecda','#f4ebd5','#d7d0b7'))
 for(let i=0;i<4750;i++){
  const x=W*rnd(i*.31),y=H*rnd(i*27+1),r=2+11*rnd(i+50)
  L(x,y,x+r*sin(i),y+r*cos(i*13),i%2?'#926d3410':'#fffef23a',.5+rnd(i+40)*1.35)
 }
 for(let i=0;i<550;i++){let a=rnd(i+84),x=rnd(543+i)*W,y=rnd(976+i)*H
 ellipse(x,y,23*a,85*a,i,'#a8815310')}
 texture(grainMap,'overlay',.24)
})
function noise(x,seed){
 let k=floor(x),d=sc(fract(x));return mix(rnd(seed+k),rnd(seed+k+1),d)*2-1
}
function crag(x,a,seed){
 return (noise(x/86,seed)*.39+noise(x/31,seed+33)*.28+noise(x/13,seed+68)*.17+noise(x/4,seed+120)*.095+noise(x/1.5,seed+210)*.04)*a
}
function mountain(fn,base,co,to,amp,seed,n){
 let Y=x=>fn(x)+crag(x,amp,seed)
 put()
 c.beginPath();c.moveTo(-1,base);for(let i=-1;i<=W+4;i+=2)c.lineTo(i,Y(i));c.lineTo(W+4,base);c.closePath()
 c.fillStyle=grad(0,base-388,0,base,co,co,to);c.fill();c.clip()
 for(let j=0;j<n;j++){
  let x=rnd(j+seed+4)*W,y=Y(x)-2+rnd(j+22)*106,l=16+155*rnd(j+43),dx=11+33*rnd(12+j)
  put(x,y,0,(x<510?-1:1),1)
  path('M0 0 q'+dx+' '+l*.52+' '+(dx*.36)+' '+l+' q'+(-dx*.18)+' '+(-l*.87)+' '+(-dx*.36)+' '+(-l),j%4===0?'#1c4a5112':'#fff5dd18')
  end()
 }
 for(let k=0;k<1150;k++){
  let x=rnd(k*3.17)*W,y=Y(x)+rnd(k+seed*2)*56
  dot(x,y,.51+3*rnd(k+81),'#08202719')
 }
 end()
}
function pine(x,y,h,i,co='#21434a',win=true){
 put(x,y,0,h/105)
 let bend=4*sin(i),X=v=>v*bend+1.2*sin(i+v*3)
 nib(0,2,bend,-105,4.6,co)
 for(let a=0;a<11;a++){
  const v=.25+a*.0703+Math.cos(i+a)*.017,l=32*(1.13-v)**.63*(.63+.48*rnd(i+a*3)),si=a%2?1:-1
  let ex=X(v)+l*si,ey=-v*106+2
  path('M'+X(v)+' '+(-105*v)+'q'+l*.55*si+' 8 '+l*si+' 1',null,co,2.3)
  for(let j=0;j<13;j++){
   const u=j/12,x2=mix(X(v),ex,u),y2=ey+4*sin(PI*u),ht=(5+6*rnd(i+j+5))*(1-u*.53)
   nib(x2-2*si,y2,x2+si*(4+4*u),y2-ht,5.4,co)
   if(win&&j%2===0)ellipse(x2,y2-ht*.80,4.3,2.08,si*-.20,'#fffcebcc')
  }
 }
 for(let a=-3;a<=3;a++)nib(bend,-94,bend+a*2.4,-111+abs(a)*2,3.7,co)
 end()
}
function house(x,y,z){
 put(x,y,0,z)
 rect(-97,-70,194,68,'#c2b092')
 for(let k=-2;k<=2;k++){rect(k*34-13,-63,26,50,'#624532');rect(k*34-11,-59,22,29,grad(0,-56,0,-25,'#eea54f','#ffea9a'))
 L(k*34,-60,k*34,-28,'#644836',3);L(k*34-12,-40,k*34+12,-40,'#654432',2)}
 for(let k of [-1,1]){
  put(0,0,0,k,1)
  rect(87,-74,8,74,'#483a32')
  path('M-1 -129Q34 -91 135 -99L105 -75Q76 -69 -1 -77Z','#213c41')
  path('M-1 -137Q43 -96 138 -103L130 -96Q59 -87 -1 -117Z','#fffced','#36515a',1)
  path('M-1 -125 Q49 -91 125 -93',null,'#c6c9b7',2)
  for(let i=0;i<17;i++)L(i*5.8,-113+i*2,3+i*6,-80,'#fee3b73e',.8)
  L(113,-87,113,-54,'#732b1e',1.9)
  ellipse(113,-62,9,14,0,red);L(113,-50,113,-33,red,2.4)
  end()
 }
 nib(0,-128,0,-158,6,inkBlue)
 for(let i=0;i<4;i++)rect(-100-i*6,i*5,200+i*12,6,i%2?'#596569':'#f1eddc')
 end()
}
const mountains=()=>layer(()=>{
 // A broken vermilion sun and horizontal mist.
 put(725,270);dot(0,0,101,grad(0,-99,0,100,'#c84928','#dc7350','#e795633d'))
 c.beginPath();c.arc(0,0,101,0,tau);c.clip()
 for(let i=0;i<500;i++)dot(202*rnd(i+9)-101,202*rnd(i+3)-101,3*rnd(i+54),'#f1be7c55')
 for(let j=0;j<18;j++){let x=-176+96*rnd(j+16);L(x,12+j*5,x+130+rnd(j+81)*140,12+j*5,'#fffbe55e',.4+3*rnd(j+7))}
 end()
 mountain(x=>282+x*.125+91*sin((x-210)*.006)-54*cos(x*.013),600,'#87978f88','#eeecda14',76,42,1050)
 mountain(x=>350+.20*x+40*sin(x*.012)-145*exp(-sq((x-312)/61)),660,'#56747bb3','#b5bca830',73,101,770)
 mountain(x=>550-x*.16-63*cos((x-845)*.014)+150*cos(x*.0034),682,'#43676bb3','#dce2cd14',84,161,550)
 for(let i=0;i<130;i++){
  let x=420+693*rnd(i+232),y=636-166*sq((x-396)/700)+14*sin(x*.013)
  pine(x,y,24+45*rnd(i+421),i,'#31575b65',false)
 }
 for(let i=0;i<76;i++){
  let y=399+rnd(i+922)*294
  rect(-20,y,W+30,.2+12*rnd(i+12),grad(0,0,W,0,'#fffcea00','#fffaeb35','#fffcea00'))
 }
 // Far right cliff, reflected on the water.
 mountain(x=>701-222*sq(x/W)+78*sin(x*.0035),737,'#1c4045','#6381807f',46,388,980)
 for(let i=0;i<65;i++){
  let x=528+rnd(i+234)*609,y=706-191*sq(x/W)+67*sin(x*.0035)
  pine(x,y,40+76*rnd(56+i),i+32,'#24494b',true)
 }
 rect(0,687,1080,74,grad(0,687,0,761,'#f7f1df00','#eee8d5aa','#ede9d9'))
 // Bank, snow pines and a warm pavilion.
 for(let j=0;j<76;j++){
  let x=-14+490*rnd(523+j),y=511+161*(x/477)+28*rnd(j*7)
  pine(x,y,80+173*rnd(j+47),j,'#385756',true)
 }
 house(286,613,.86)
 for(let i=0;i<19;i++){
  let x=78*rnd(i+63)+i*23-23,y=531+.29*x+35*rnd(i+26)
  pine(x,y,x>157&&x<367?42+42*rnd(i+768):86+128*rnd(i+52),i+89,inkBlack,true)
 }
 path('M-50 534 Q222 585 346 619 Q456 643 557 711 L-50 734Z',grad(0,557,0,726,'#132f30','#24484a','#7a8580'))
 path('M-30 505 Q68 501 173 563 Q229 589 343 607 Q466 637 549 700 Q274 628 136 609 L-23 541Z','#f4f1e2')
 for(let j=0;j<620;j++){
  let x=rnd(j+376)*535,y=552+.271*x+(1-x/585)*144*rnd(j+680)
  nib(x-13,y,x+3,y-14*rnd(115+j),2+rnd(j+321)*8,j%3?'#1836398b':'#e8ddbc7a')
 }
 for(let j=0;j<58;j++){let x=rnd(j+20)*1080,y=700+53*rnd(j+170),w=53+140*rnd(j*3)
  rect(x-w,y,w*2,.7+rnd(j+2)*3,grad(x-w,y,x+w,y,'#fdfbf000','#fdfbe6c4','#fdfbf000'))}
})
let terrain=mountains()
const snowbank=layer(()=>{
 rect(0,703,W,1230,grad(0,703,0,1800,'#efe9d900','#f5f1e5','#f7f1df','#e4e5d6'))
 for(let k=0;k<190;k++){
  let x=W*rnd(k+31),y=727+1038*rnd(k+361),r=45+207*rnd(k+2)
  ellipse(x,y,r,5+rnd(k+221)*18,-.065*sin(k),'#bebdac0e')
 }
})
const reflection=()=>layer(()=>{
 rect(0,695,W,1227,grad(0,695,0,1850,'#9dcac000','#8eb9aeac','#438e8cae','#246a70cd','#153b44'))
 put(0,1438,0,1,-1);fade(.21);c.drawImage(terrain,0,0);end()
 for(let j=0;j<2800;j++){
  let x=rnd(j+13)*1080,y=721+1200*rnd(j+77),a=28+rnd(j+919)*96
  rect(x,y,a,.34+1.8*rnd(j+343),j%4?'#fff2c721':'#13404a18')
 }
 for(let i=0;i<123;i++){let x=rnd(i+33)*W,y=748+1090*rnd(i+48)
  put(x,y);fade(.37);ellipse(0,0,3+rnd(i+31)*34,1.52+3*rnd(i+352),-.09,oldGold);end()}
})
let pond=reflection()
function frontRock(side){
 put(side?1100:-58,side?1762:1710,0,side?-1:1,1)
 path('M-40 -104L61 -222L90 -215L158 -146L179 -79L218 -73L310 8L328 100L440 149L541 289H-24Z',grad(0,-140,140,243,'#355958','#244445','#122c31'))
 for(let j=0;j<420;j++){
  let x=141*rnd(j+33)+223*rnd(j+127),y=-204+x*.75+185*rnd(j+43)
  nib(x,y,x+36*rnd(j+76),y-63*rnd(j+55),4+rnd(j+133)*22,j%3?'#0a292c9c':'#6483797a')
 }
 for(let j=0;j<56;j++){let x=43+274*rnd(j+1),y=-165+x*.70+40*rnd(j+23)
  let hx=x-24+94*sin(j*3),hy=y-44-rnd(j+9)*217
  path('M'+x+' '+y+'Q'+x+' '+(hy-13)+' '+hx+' '+hy+' Q'+(x-6)+' '+(hy-23)+' '+(x-8)+' '+y,j%4?'#112d30':'#b89c60')
 }
 end()
}
const bank=layer(()=>{frontRock(0);frontRock(1)})


function brush(x,y,a,squash,wet){
 put(x,y,a,1,1-.12*squash)
 // The tip flexes against the paper while the ferrule stays on axis.
 put(-squash*28,0)
 rect(-28,-1300,56,1115,grad(-27,0,28,0,'#361c0e','#a95220','#e39942','#a34e1f','#341f12'))
 for(let i=0;i<26;i++){let xx=rnd(i+162)*50-25;L(xx,-1045,xx,-204,i%3?'#2b1b1252':'#e5ac5166',1.1)}
 for(let y of [-583,-391,-218]){rect(-29,y-7,58,14,'#332619');rect(-30,y-5,60,2,'#e4bf79');L(-31,y+3,30,y+3,'#b78840',1.5)}
 rect(-33,-218,66,85,grad(-33,0,33,0,'#061315','#456260','#293e39','#061311'),inkBlack,1,3)
 for(let z of [-212,-198,-156,-140])rect(-34,z,68,4,'#c6954b')
 let off=28*squash
 let shape='M-32 -133Q-54 -65 '+off+' 1 Q55 -62 32 -133Z'
 path(shape,grad(0,-140,0,-18,'#8c7350','#e0c5a0','#9a9175','#303332','#0e1517'),inkBlack,1.3)
 for(let j=0;j<65;j++){
  let k=(j-32)/32
  line('M'+k*32+' -132 Q'+k*48+' -61 '+(off+1.5*sin(j))+' '+(-rnd(j+46)*7),j%4===1?'#ffe3a941':'#0f1b2099',.52+1.25*rnd(j+32))
 }
 path('M-29 -55Q-17 -63 9 -71 Q18 -76 34 -74 Q27 -32 '+off+' 1 Q-20 -31 -29 -55','#131e22ac')
 end();end()
}
function ring(x,y,r,op,tone='#416870',k=.38,w=3){
 put(x,y,0,1,k);fade(op)
 for(let i=0;i<3;i++){
  pen(i===1?'#f8e9b8':tone,(i===1?2.5:1.2)*w)
  c.beginPath();c.arc(0,0,max(.01,r-10+i*6),-1+.21*i,4.3+.084*i);c.stroke()
 }
 end()
}
const bloom=layer(()=>{
 put(150,150)
 for(let i=0;i<40;i++){
  c.beginPath()
  for(let j=0;j<=136;j++){let a=tau*j/136,r=37+i*.73+8*sin(a*4+i*.1)+9*rnd(i*20+j*3)+3*sin(a*14)
   c.lineTo(r*cos(a),r*sin(a)*.95)}
  ink(i<21?'#10232b4d':'#13293016')
 }
 for(let i=0;i<173;i++){
  let a=i*5.34,r=50+62*rnd(i+17)**3;dot(r*cos(a),r*sin(a),.4+3*rnd(i+85)**2,'#1421248b')
 }
 end()
},300,300)
function inkspill(t,x,y){
 let age=max(0,t-3.16),grow=out(q(age/.57)),absorb=s(t,4,8.8)
 if(t<3.16)return
 put(x,y);fade(1-s(t,9.7,11.22))
 if(age<1.65)ring(0,1,269*out(age/1.65>1?1:age/1.65),.7*(1-age/1.65),'#456464',.42,1.7)
 for(let i=0;i<29;i++){
  let a=i*17.08,k=1+3*rnd(i+51)
  let p=q(age/(.31+.47*rnd(i+12))),r=(74+149*rnd(42+i))*out(p)
  put(r*cos(a),r*.71*sin(a)-55*bump(p),a);fade(.69*(1-absorb))
  ellipse(0,0,k*1.82,k,0,inkBlack);end()
 }
 put(0,0,.15*age,.03+grow*(.71+absorb*.46))
 paste(bloom,-150,-150)
 for(let i=0;i<54;i++){
  let a=2.4*i,len=58+absorb*34*rnd(i)
  put(0,0,a)
  let b=.8+sin(7*i+age*.3)*.27
  path('M28 -5 Q56 -4 '+(len*b)+' -12 Q'+(len*b+7)+' 7 '+(len*1.12)+' 11 Q54 0 45 16Z','#2c465515')
  end()
 }
 end();end()
}
function fin(t,scale,light,i){
 let A=63*sin(4.92*t-.7)+21*sin(t*2.31),B=38*sin(5.1*t+.8),len=177+17*sin(3*t)
 put(0,0,0,max(.002,scale),max(.002,scale))
 for(let j of [-1,1]){
  put(0,0,0,1,j)
  let a=j*A,b=j*B,tipx=-len+17*j*sin(t*3.39),tipy=132+a
  let left='M0 -10 Q-58 '+(b-30)+' -113 '+(a+47)+' Q-156 '+(a+108)+' '+tipx+' '+tipy
  let dw=left+' Q-97 '+(a+110)+' -77 '+(a+77)+' Q-58 '+(b+25)+' -26 21L0 12Z'
  let color=light?['#962318','#d7481e','#e67a32bd','#f59b5099']:['#102028','#122c34','#163039dc','#b13c28c4']
  path(dw,grad(0,0,-159,110,...color),light?'#993926ac':'#263839c0',1.7)
  for(let l=0;l<16;l++){
   let v=l/15,ex=mix(tipx,-68,v),ey=mix(tipy,a+46,v)+14*sin(3*v)
   line('M-7 7 Q-54 '+(b-32+v*66)+' -90 '+(a+31+v*16)+' Q-117 '+(a+72+v*8)+' '+ex+' '+ey,l%4?'#eab87273':'#f8e2a8a5',l%4?1.25:1.98)
  }
  for(let j=0;j<9;j++){let y=tipy-28+rnd(j+5)*29
   nib(tipx+22,y,tipx-19*rnd(11+j),y+32*rnd(74+j),1+rnd(j+11)*4,'#af5131a0',j)}
  end()
 }
 end()
}
function koi(x,y,angle,t,size,tail,form=1,light=false){
 put(x,y,angle,size)
 const tailX=-132,sy=sin(5.12*t),tip=sy*32,back=tip*.3
 put(tailX,tip,-.33*sy);fin(t,tail,light,1);end()
 for(let sign of [1,-1]){
  put(1,sign*42,sign*(-.28+.29*sin(t*5.2+sign)),form,form*sign)
  path('M3 -15C-31 -2 -104 8 -98 65Q-57 73 -34 58Q9 34 3 -15Z',grad(-4,0,-80,62,light?'#c13521':'#132d36','#893a2ed2','#d77836ae'))
  for(let i=0;i<15;i++){line('M-2 -3 Q-36 30 '+(-91+i*4.69)+' '+(62-12*cos(i*.38)),i%3?'#f7c97894':'#ffdca973',.9)}
  end()
 }
 const shape='M99 0 C98 -38 48 -63 2 -63 C-72 -63 -77 '+(tip-12)+' -139 '+(tip-15)+' Q-127 '+tip+' -139 '+(tip+15)+' C-68 '+(tip+16)+' -81 61 2 61C63 61 99 37 99 0Z'
 path(shape,grad(0,-68,3,70,...(light?['#f09243','#c33219','#a92517','#ee843c']:['#677669','#152b31','#0b1d25','#2b484c'])),light?'#91412b':inkBlack,1.75)
 put()
 c.clip(new Path2D(shape))
 for(let row=-5;row<=5;row++){
  for(let j=0;j<9;j++){
   let xx=29-j*20+(row%2)*10,yy=12*row+sq(j/8)*tip
   if(xx>35)continue
   put(xx,yy,.12*row);pen(j%3===0?'#e1b45eb0':'#c899546f',1.65)
   c.beginPath();c.arc(0,0,12.7,.69*PI,1.31*PI);c.stroke();end()
  }
 }
 for(let i=0;i<251;i++){let x=-130+218*rnd(7*i),y=-68+136*rnd(i+53);dot(x,y,rnd(i+10)*2.4,i%3?'#120d051d':'#fae5a338')}
 path('M31 -58Q4 -25 34 3 Q26 24 41 59Q63 53 81 39Q53 2 70 -51Z',light?'#fee1a9':(red===config.defaultAccent?'#bd3923':red))
 path('M73 -21Q44 -29 40 -7Q47 16 57 20Q84 6 73 -21',red!==config.defaultAccent?red:light?'#b32e1d':'#d46232')
 line('M34 -52 Q9 -2 37 55','#f9ce7b',2.5)
 end()
 for(let k of [-1,1]){
  dot(73,k*35,12.1,'#dfb664','#151918',1.9);dot(75,k*35,7.4,'#0b161c');dot(78,k*35-2,2.56,'#ffeed0')
  line('M95 '+(k*9)+' Q119 '+(k*22)+' 116 '+(k*(49+6*sin(4*t))),light?'#a6341a':'#121f22',2.1)
 }
 path('M83 -10Q113 0 83 10Q97 3 83 -10','#260e08')
 put(-50,back,-.08*sy)
 path('M38 -5Q-4 -24 -48 3Q-19 15 38 -5',light?'#8e271c':'#061922')
 nib(48,-6,-42,1,3.1,'#dfa14b')
 end();end()
}
// The boat is built on its hull line. Its reflection follows the same heave.
function junk(t,show,warm){
 const u=s(t,11.18,19.85),rock=.039*sin(t*2.8)
 const x=503+155*u-26*sin(PI*u*2),y=1014+94*sin(u*PI)-40*u+7*cos(t*3.12)
 const size=(.72+.26*show)*(1-.21*u)
 put(x,y,0,size)
 fade(show)
 for(let j=0;j<5;j++){
  let v=fract(.47*t+.2*j)
  ring(-15-91*v,14+13*v,124+185*v,.55*bump(v)*warm,'#fff8d4',.16,2.8)
 }
 function hull(){
  put(0,0,rock)
  path('M-226 -59 Q-44 -11 225 -72 Q198 -18 144 0 Q44 14 -146 1 Q-202 -14 -226 -59Z',grad(-60,-57,-57,9,'#0f2427','#274442','#071820'),inkBlack,4)
  line('M-211 -47 Q-48 -3 213 -61','#dec27b',3)
  for(let k=0;k<17;k++)nib(-150+19*k,-26,-136+19*k,-19,2,'#ffe69b82',k)
  L(-19,-39,-19,-337,inkBlack,9)
  L(-17,-310,158,-58,'#69492a',2)
  L(-20,-310,-187,-55,'#58462e',2)
  let v=.5+.5*sin(t*3.4)
  put(-18,-55,0,1,max(.005,s(t,9.5,11.28)))
  let sail='M5 -8 L5 -253 Q'+(136+v*17)+' -170 154 -24 Z'
  path(sail,grad(0,-90,154,-38,'#c8a262','#fff0c4','#f5db92'),inkBlue,4.8)
  for(let i=0;i<6;i++){
   let w=147-8*i-2.7*i*i
   L(5,-14-i*38,w,-29-i*37,inkBlue,2.4)
  }
  path('M-10 -14 L-10 -207 Q-103 -133 -124 -24Z','#fff2d3',inkBlue,4)
  for(let i=0;i<5;i++)L(-10,-23-i*37,-118+i*16,-31-i*37,'#543819',2)
  dot(47,-110,22,red)
  path('M0 -281 Q-42 '+(-293+17*v)+' -98 -267 Q-53 '+(-275+17*v)+' 0 -256Z',red)
  end()
  put(-161,-72,.04*sin(2*t))
  L(0,29,0,-49,inkBlack,5);L(0,-47,36,-47,inkBlack,4);L(30,-47,30,-34,inkBlack,2)
  halo(31,-18,64,'255,215,112',.58+.12*v)
  ellipse(30,-20,13,18,0,red);ellipse(30,-20,6,13,0,'#ffe997')
  L(30,-1,30,15,red,2);end();end()
 }
 put(2,17,0,1,-.47)
 fade(.34*warm);hull();end()
 for(let j=0;j<13;j++) L(-120+54*sin(j+t*3),29+j*7,107+37*sin(t*3+j),28+j*7,'#39716c87',4)
 hull()
 end()
}
function lotus(t,show){
 const open=s(t,10.47,14.5)
 put(509,1014+9*sin(t*2.8),0,.62+.42*show)
 fade(show)
 for(let i=0;i<4;i++){
  let v=fract(t*.37+i*.25)
  ring(0,35,100+322*v,bump(v)*.68,'#ffedc6',.22,3)
 }
 for(let i=0;i<3;i++){
  put((i-1)*132,42+i*18,.12*cos(i+t),1,.24)
  path('M0 0 L186 -36 A190 146 0 1 0 183 38Z',grad(0,0,160,4,'#1c4745','#70906a'),inkBlue,4)
  for(let j=1;j<=17;j++)L(0,0,170*cos(.35*j),126*sin(.35*j),'#a7b781',1.7)
  end()
 }
 for(let i of [-3,3,-2,2,-1,1,0]){
  put(0,31,i*(.10+.30*open)+.025*sin(t*2.56+i),1,1-.10*abs(i))
  path('M0 0 Q-144 -102 0 -267 Q135 -85 0 0Z',grad(0,-254,0,0,red,'#f8d7b8','#fff8db'),red,3)
  line('M0 -241Q-24 -123 0 -22',red+'a0',1.8)
  end()
 }
 for(let i=0;i<12;i++){
  let x=(i-5)*8,y=-30+16*cos(i*.32+t)
  L(0,36,x,y,oldGold,3);dot(x,y,6,'#ffdc6c',oldGold,1)
 }
 end()
}
function plaque(t){
 if(t<15.92)return
 let k=out(ramp(t,15.92,17.01)),p=s(t,18.48,19.55),flip=cos(PI*p)
 put(223,-642+964*k,.058*sin((t-16.6)*4.6)*exp(-max(0,t-16.6)*1.72))
 L(-46,70,0,-134,red,4);L(46,70,0,-134,red,4);L(0,-134,0,-445,red,5)
 dot(0,-134,14,red);dot(0,-134,7,oldGold)
 put(0,0,0,max(.008,abs(flip)),1)
 c.shadowColor='#2c190936';c.shadowBlur=26;c.shadowOffsetX=9;c.shadowOffsetY=14
 rect(-104,15,208,520,'#efe0bb',null,1,4)
 c.shadowBlur=0;c.shadowColor='transparent'
 rect(-96,23,192,504,'#f7f1df','#9b703f',2)
 rect(-88,31,176,488,null,'#ba8f4c',1)
 for(let i=0;i<87;i++)L(-91,39+rnd(i+65)*467,90,38+rnd(i+65)*467,'#89591d12',rnd(i+51)*.86)
 for(let k of [-1,1])dot(k*46,67,7,inkBlack,oldGold,3)
 let title=flip>=0?ART.before:ART.after
 for(let i=0;i<2;i++)text(-2,168+i*140,title[i],129,inkBlack,'"Xingkai SC","Kaiti SC",serif',700)
 put(0,438,-.088);rect(-33,-36,66,72,red,red,1,5);rect(-29,-32,58,64,null,'#fbe5b7',2);text(-1,2,ART.seal,48,'#fae6b7',fontInk,500);end()
 end();end()
}
function scene(t){
 const warm=s(t,11.50,15.40),show=s(t,9.44,10.52),age=t-11.39
 paste(base);paste(terrain);paste(snowbank)
 if(warm>0){
  put()
  c.beginPath();c.ellipse(509,1003,1392*warm,1182*warm,0,0,tau);c.clip()
  paste(pond,0,0,s(t,11.51,12.16))
  end()
  for(let i=0;i<5;i++){
   let v=ramp(t,11.55+i*.24,14.7+i*.24)
   if(v>0&&v<1)ring(506,1019,1010*v,(1-v)*.92,'#f9f2c7',.72,2.1)
  }
  put();fade(warm)
  for(let i=0;i<90;i++){
   const x=712+196*sin(i*3.22+t*.64),y=756+666*fract(i*.119+t*.024),w=41*rnd(i+124)+17
   rect(x-w,y,w*2,1.9+3.8*rnd(i+145),grad(x-w,0,x+w,0,'#fad57600','#ffeca2b8','#fad57600'))
  }
  end()
 }
 paste(bank)
 put();fade(1-.95*warm)
 for(let i=0;i<226;i++){
  const d=rnd(i+480),x=W*fract(rnd(i+12)+.009*t)+23*sin(t*1.9+i)-8,y=H*fract(rnd(i+280)+t*(.024+.059*d))
  dot(x,y,1.15+5*d**3,i%5?'#fffef4d1':'#fefefe95')
 }
 end()
 if(t<3.18){
  let x=503+54*(1-s(t,0,1.45)),y=513+71*sin(t*1.1)-142*s(t,2.25,3.28)
  brush(x,y,.52+.19*sin(t*.71),0,1)
  let d=ramp(t,2.32,3.16),a=mix(y-4,1012,d*d),sz=11+22*s(t,.08,2.35)
  put(x,a,0,sz/32,sz/32)
  path('M0 -61 Q-12 -22 -26 -1 Q-42 38 0 39 Q42 38 26 -1 Q18 -18 0 -61',inkBlack)
  ellipse(-15,3,6,11,.4,'#d4d9c5b7');end()
 }else if(t<4.59){
  let r=s(t,3.18,4.52)
  brush(503+756*r,344-481*r,.67,0,1)
 }
 inkspill(t,503,1014)
 if(t>4&&t<8.40){
  let Come=s(t,4.32,5.5),back=s(t,5.81,7.35)
  let p=Come*(1-back)
  brush(1410-812*p+7*sin(8*t),1014-68*p-62*back,.93-.16*p,.2,1)
  for(let i=0;i<2;i++){let v=ramp(t,6.67+i*.44,8.6+i*.44);if(v>0&&v<1)ring(504,1014,86+263*v,.36*bump(v),'#956b36',.70,1.7)}
 }
 // The tip draws the caudal fin. The spine is driven independently from the path.
 if(t>8.55&&t<11.69){
  let p=s(t,8.58,9.43),u=s(t,9.43,10.36),w=s(t,10.32,11.65)
  const up=ART.motif!=='fish',x=503-(up?18:239)*u+677*w,y=1014-1330*(1-p)-(up?311*u:141*sin(u*PI))-1187*w
  if(p>.95){put(503,1014);fade(1-s(t,10.14,10.88));nib(0,0,x-504,up?-311*u:-89*sin(PI*u)-u*67,up?10:26,inkBlack);end()}
  brush(x,y,.52+.08*cos(t*4),.64*bump(u),1)
 }
 if(show>0 && ART.motif==="boat")junk(t,show,warm)
 else if(show>0 && ART.motif==="lotus")lotus(t,show)
 else if(show>0){
  let g=max(0,t-11.32),theta=-PI*.5+g*.882
  let x=503+(253*cos(theta)-51*sin(g*.73))*s(t,11.28,12.1)
  let y=1014+(153*sin(theta)+151-78*sin(g*.37))*s(t,11.22,12.11)
  let a=atan2(158*cos(theta)-29*cos(.37*g),231*(-sin(theta))-37*cos(.73*g))*s(t,11.35,11.89)
  let k=(.65+.44*show)*(1-.25*s(t,14.5,17.55))
  for(let j=0;j<8;j++){
   let u=fract(.71*t+rnd(j+811))
   put(x,y,a);fade(warm*(1-u)*.42)
   ellipse(-220*k-u*76,46*sin(j*7+t)+u*58,46*u,14*u,0,null,'#fff2bc',2.2);end()
  }
  put();fade(show);koi(x,y,a,t,k,show,show);end()
  if(t>=13.56){
   for(let i=0;i<3;i++){
    let delay=i*.86,tt=t-13.56-delay
    if(tt<0)continue
    let a=tt*.62+i*2.29-1.8,xx=529+394*cos(a),yy=1084+277*sin(a)
    put();fade(s(tt,0,1.8)*.9);koi(xx,yy,atan2(347*cos(a),-394*sin(a)),t+2.49*i,.31+i*.034,1,1,true);end()
   }
  }
 }
 if(warm>.04){
  put();fade(warm)
  for(let i=0;i<55;i++){
   let v=fract(i*.619+t*.056),x=rnd(i+431)*1160-40+52*sin(i+1.4*t),y=772+v*1154
   put(x,y,t*.91+i);fade(.64*bump(v));path('M-11 1Q-2 -11 9 -3Q6 6 -11 1Z',i%3?'#ddab49':'#fff7be');end()
  }
  end()
 }
 texture(grainMap,'overlay',.17)
 plaque(t)
}
