// Original two-colour comic. All curves and poses are evaluated at the requested time.
const B='#121316',K='#080a0f',I='#fff7df',G='#d6d3c4',P='#eee6ce',grey='#52565a'
let R=style.accent
function slash(x,y,a,w,k,co=B){put(x,y,a);path('M0 0 L'+w+' '+(-k*.35)+' L'+(w*.57)+' '+(k*.62)+'Z',co);end()}
function hatch(d,spacing=10,tone=B,wd=2,tilt=.55){
 put();c.clip(new Path2D(d))
 for(let i=-950;i<=1500;i+=spacing)L(i-tilt*820,-820,i+tilt*1650,1650,tone,wd)
 end()
}
const dotTile=layer(()=>{dot(2.7,2.9,1.8,'#090b10af');dot(9.3,9.1,1.8,'#090b10af')},13,13)
function screen(d){path(d,c.createPattern(dotTile,"repeat"))}
function star(x,y,sz,col){
 put(x,y,.12,sz/50);path('M0 -57Q2 -6 40 -2Q6 2 0 54Q-1 4 -39 0Q-4 -3 0 -57Z',col);end()
}
function sweat(x,y,k,side){
 put(x,y,side*.31,k)
 path('M0 -38 Q-26 -1 -19 12 C-10 34 30 24 18 -2Z',I,B,3.5);line('M-11 0Q-13 10 -6 12',grey,3);end()
}
let gaze=null
function eye(x,y,side,t,fear,relief){
 const focus=s(t,7.14,7.96)*(1-s(t,10.5,11.46))
 let blink=0
 for(const a of [1.09,2.16,3.87,6.42,7.72,9.03,9.69,10.68,11.56,12.91])blink=max(blink,bump((t-a)/.16))
 let upper=2+fear*7
 put(x,y,.04*side)
 if(blink>.64){
  line('M-51 4Q-6 23 49 4',K,5.7)
 }else{
 put(0,0,0,1,max(.21,1-blink*.89)*(.82+.29*fear))
 let d='M-58 4 Q-50 -61 2 -56 Q58 -55 57 0 Q49 57 -5 52 Q-61 50 -58 4Z'
 path(d,'#fffef4',B,4)
 const x1=gaze===null?-15+31*focus+6*sin(5*t)*fear-4*side:22*gaze-4*side,y1=gaze!==null?3:14+6*focus-28*band(t,3.48,4.70,.25)-19*band(t,11.37,13.23,.38)
 put();c.clip(new Path2D(d));let r=31-12*fear+3*relief
 dot(x1,y1,r,B)
 dot(x1+7,y1-11,5+3*relief,I)
 dot(x1-5,y1+9,2.7,P);end()
 line('M-58 5Q-48 -62 6 -56Q44 -56 57 -10',B,8)
 if(side===1){slash(45,-33,-.5,30,9);slash(50,-21,-.31,25,6)}
 else{slash(-46,-29,-2.66,27,8);slash(-48,-20,-2.89,21,7)}
 end()}
 put(0,-80-10*fear+5*side,.08*side+side*.29*fear-side*.14*relief)
 path('M-48 3 Q-2 -24 46 -4 L38 3 Q4 -5 -47 9Z',B)
 end()
 put(0,51,0,1,.84)
 if(fear>.02){
  fade(fear)
  path('M-47 4Q-17 38 48 3Q1 54 -47 4Z','#aaa699')
  line('M-47 7 Q-16 33 29 13',B,3)
  for(let j=0;j<7;j++)L(-19+j*9,24-j, -13+j*9,13-j,B,1.5)
 }
 end();end()
}
function face(x,y,a,t,fear,relief,k=1){
 put(x,y,a,k)
 // Hair volume. Crescent jaw and uneven fringe are independent from the eyes.
 const hair='M-205 80 Q-266 -4 -232 -109 Q-259 -74 -265 -59 Q-239 -224 -109 -256 Q-181 -256 -191 -237 Q-79 -291 12 -271 Q149 -289 217 -166 Q271 -86 247 9 Q248 108 286 136 Q260 137 243 117 Q260 166 294 176 Q243 195 201 174 Q164 222 94 207 L-158 203 Q-245 197 -274 145 Q-232 155 -208 131 Q-268 143 -286 111 Q-242 114 -205 80Z'
 path(hair,K,I,7)
 path('M-180 -152 C-213 -45 -191 117 -117 159 Q-39 215 31 200 Q160 168 184 38 Q212 -123 80 -177 Q-52 -224 -180 -152Z',I,B,6.2)
 const shade='M32 199 Q178 157 183 40 L159 -101 L111 -137 Q194 49 82 146Z'
 path(shade,'#cbc7b5');screen(shade)
 for(let side of [-1,1]){
  put(side*181,71,side*.15,side,1)
  path('M-18 -25 Q29 -63 40 -11Q42 37 1 38L-9 2Z',P,B,5.6)
  line('M7 -17Q22 -30 26 -9 Q5 -7 8 15',B,3)
  dot(10,41,8,R,B,2.7)
  end()
 }
 eye(-84,-8,-1,t,fear,relief);eye(58,-16,1,t,fear,relief)
 path('M-22 23L-32 56L-16 59',null,B,4.8)
 line('M-16 64Q-3 64 1 59','#7d756c',2.6)
 for(let side of [-1,1]){put(-6+side*119,74+side*-9,-.28)
  for(let j=0;j<6;j++)L(-28+10*j,9,-17+10*j,-9,j%3?'#cf422eb3':B,1.75)
  end()}
 let mouth=10+13*band(t,2.46,4.2,.53)+13*relief
 put(-12,109)
 if(fear>.47){line('M-40 8l14 -12l13 10l14 -10l15 9l13 -10l11 8',B,5.9)}
 else if(relief>.3){path('M-34 -5Q3 7 34 -12 Q5 46 -34 -5Z',B);path('M-16 9Q1 5 15 12 Q0 23 -16 9Z',R)}
 else {ellipse(0,1,mouth,mouth*.61,0,B)}
 end()
 // The dark fringe, pen scratches and two red hair pins.
 path('M-208 -10 Q-255 -147 -144 -209Q-36 -271 102 -209Q220 -178 214 4Q152 13 133 -147Q124 -96 130 -82Q57 -116 56 -185Q11 -122 -78 -112Q-50 -129 -38 -164Q-103 -105 -159 -78L-177 72Z',K)
 for(let j=0;j<19;j++){
  let x=-216+j*13,y=-25-j*7
  line('M'+x+' '+y+'Q'+(-157+j*5)+' '+(-211-1.31*j)+' '+(37+j*2)+' '+(-224-1.17*j),j%4?'#373f45':'#818583',1.3+1.2*rnd(j))
 }
 for(let j=0;j<9;j++){
  let x=152+j*8
  line('M'+(136+j*5.4)+' -176 Q'+(x+45)+' -119 '+x+' '+(-22+j*7),j%3?'#303439':'#6c6e6b',2.5)
 }
 path('M-187 -108 Q-179 -198 -75 -203Q-122 -177 -132 -150L-119 -168L-121 -153L-157 -119L-148 -143Z','#bac1bf7c')
 path('M-83 -234 Q-8 -291 51 -243 Q131 -208 161 -261 Q140 -156 16 -213Z',B)
 line('M-59 -227Q-2 -269 37 -246',I,2.5)
 line('M24 -201 Q91 -235 116 -179 Q141 -111 170 -109',I,1.8)
 for(let i=0;i<2;i++)rect(141+i*10,-113+i*26,74,15,R,'#fe6b52',1.1,7)
 if(fear>.05){
  put();fade(fear)
  for(let i=0;i<11;i++){let x=-39+12*i;L(x,-104,x+6,-64-20*rnd(i+22),i%3?'#846e524d':'#1c22227d',1.8)}
  sweat(225,45+47*fract(t*.97),.84,1)
  sweat(-218,71+42*fract(t*.64),.54,-1)
  end()
 }
 end()
}
