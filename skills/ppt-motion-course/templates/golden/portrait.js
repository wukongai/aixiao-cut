// Original six-shot illustration sequence for the portrait lesson only.
function portraitFilm(lesson,style){
const DURATION=lesson.duration;
const CUES=lesson.cues.map(q=>[Math.round(q.start*30)/30,q.text.replace(/\n/g,'|')]);
// Original composition for a single course excerpt. All times are absolute seconds.
const cv=document.createElement("canvas"), c=cv.getContext("2d",{alpha:false,willReadFrequently:true});
cv.width=1080;cv.height=1920;cv.className="illustration";
let theme={};
const W=1080,H=1920,CX=498,pi=Math.PI,tau=2*pi;
const sans='"PingFang SC","Hiragino Sans GB","Noto Sans CJK SC",sans-serif';
const song='"Songti SC","STSong","Source Han Serif SC","Noto Serif CJK SC",serif';
const digit='"Avenir Next","Arial Black",sans-serif';
const stop=(v,a=0,b=1)=>Math.max(a,Math.min(b,v)), lerp=(a,b,t)=>a+(b-a)*t;
const ein=v=>1-(1-stop(v))**3, smooth=v=>stop(v)**2*(3-2*stop(v));
const travel=(t,a,d)=>smooth((t-a)/d), reveal=(t,a,d)=>ein((t-a)/d);
function group(fn,alpha=1){if(alpha<=0)return;c.save();c.globalAlpha*=stop(alpha);fn();c.restore()}
function place(x,y,sc,r,fn,alpha=1){group(()=>{c.translate(x,y);c.rotate(r);c.scale(sc,sc);fn()},alpha)}
function ink(style,w=0){if(!w){c.fillStyle=style;c.fill()}else{c.lineWidth=w;c.strokeStyle=style;c.stroke()}}
function rect(x,y,w,h,r,k,s=0){if(w<=0||h<=0)return;c.beginPath();c.roundRect(x,y,w,h,r);ink(k,s)}
function ball(x,y,r,k,s=0){c.beginPath();c.arc(x,y,r,0,tau);ink(k,s)}
function path(d,k,w=0){const p=new Path2D(d);if(w){c.strokeStyle=k;c.lineWidth=w;c.stroke(p)}else{c.fillStyle=k;c.fill(p)}}
function line(x,y,u,v,k,w=2){c.beginPath();c.moveTo(x,y);c.lineTo(u,v);ink(k,w)}
function arc(x,y,r,a,b,k,w=3){c.beginPath();c.arc(x,y,r,a,b);ink(k,w)}
function grad(x,y,u,v,cols){const g=c.createLinearGradient(x,y,u,v);cols.forEach((k,i)=>g.addColorStop(i/(cols.length-1),k));return g}
function shadow(col,blur,y=6,x=0){c.shadowColor=col;c.shadowBlur=blur;c.shadowOffsetY=y;c.shadowOffsetX=x}
function clip(x,y,w,h,r=0){c.beginPath();c.roundRect(x,y,w,h,r);c.clip()}
function text(str,x,y,size,fill,opt={}){
  const {font=sans,weight=700,align='center',spacing=0,stroke=0,max=790}=opt;
  c.save();c.textAlign=align;c.textBaseline='middle';c.letterSpacing=spacing+'px';
  const setup=()=>c.font=weight+' '+size+'px '+font;
  setup();const initial=c.measureText(str).width;if(initial>max){size*=max/initial;setup()}
  c.fillStyle=fill;c.fillText(str,x,y);
  if(stroke){c.strokeStyle=fill;c.lineWidth=stroke;c.strokeText(str,x,y)}
  c.restore();
}
function randGen(seed){return ()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296)}
function sheet(colors,grain,grid=0){
 const p=document.createElement('canvas');p.width=W;p.height=H;
 const g=p.getContext('2d'),fill=g.createLinearGradient(0,0,W,H),random=randGen(138);
 colors.forEach((col,i)=>fill.addColorStop(i/(colors.length-1),col));g.fillStyle=fill;g.fillRect(0,0,W,H);
 const buf=g.getImageData(0,0,W,H);
 for(let j=0;j<buf.data.length;j+=4){const v=grain*(random()-.5);for(let k=0;k<3;k++)buf.data[j+k]+=v}
 g.putImageData(buf,0,0);
 if(grid){g.fillStyle='#31465c21';for(let x=0;x<W;x+=grid)for(let y=0;y<H;y+=grid)g.fillRect(x,y,2,2)}
 return p;
}
function burst(x,y,r,k,count=8,angle=0){
 place(x,y,r,angle,()=>{for(let i=0;i<count;i++){c.rotate(tau/count);rect(-.115,-1,.23,1.075,.03,k)}})
}
function pointer(x,y,r,sc=1){
 place(x,y,sc,r,()=>{
    group(()=>{shadow('#08234540',10,4);path('M0 0 L24 81 L39 56 L65 89 L79 79 L51 46 L81 35 Z','#fff')});
    path('M0 0 L24 81 L39 56 L65 89 L79 79 L51 46 L81 35 Z','#142238',5);
 })
}
const pagesAt=[0,1,2,3,5,7], starts=pagesAt.map(i=>CUES[i][0]);
function subtitle(t,style){
 const ix=CUES.findLastIndex(row=>row[0]<=t);if(ix<0)return;
 const [at,words]=CUES[ix],end=ix+1<CUES.length?CUES[ix+1][0]:DURATION;
 const font=style===1?song:sans;
 const dark=theme.sub||['#122242','#172f29','#202631'][style],hit=['#285fef','#9c4125','#b73424'][style];
 const y=1418;
 const box=words.split('|');
 const maxlen=Math.max(...box.map(s=>[...s].length));
 const size= Math.min(style===1?56:54,755/maxlen);
 const gap=69;
 const fade=.83+.17*reveal(t,at,.055);
 group(()=>{
  const vy=box.length===1?y:y-26;
  for(let k=0;k<box.length;k++){
   text(box[k],CX,vy+k*gap,size,dark,{weight:style===1?900:650,font,stroke:style===1?.75:.45,max:764,spacing:1});
  }
 },fade)
}

if(style==="A"){
// Painted paper landscape for this single lesson. All scenery is vector artwork.
const STYLE=1,stock=sheet(['#f6f1e4','#fffcf2','#f4ead6'],14);
let inkA='#1e3832',rust='#a43321',goldA='#9f7e43',paper='#fffaf0',faded='#b69864';
function serif(str,x,y,sz,col=inkA,opt={}){text(str,x,y,sz,col,{font:song,weight:900,spacing:1.5,stroke:.92,...opt})}
function paintHills(){
 const layer=document.createElement('canvas');layer.width=1800;layer.height=1240;
 const a=layer.getContext('2d'),random=randGen(10);a.scale(2,2);a.lineCap='round';
 function gradient(y0,y1,colors){const g=a.createLinearGradient(0,y0,0,y1);colors.forEach((v,i)=>g.addColorStop(i/(colors.length-1),v));return g}
 a.fillStyle=gradient(0,370,['#c4d7c9','#f3e6c7','#fad6a0']);a.fillRect(0,0,900,620);
 a.fillStyle=gradient(355,650,['#fce7b1','#73a198','#316763']);a.fillRect(0,355,900,300);
 a.fillStyle='#e88047';a.beginPath();a.arc(600,165,79,0,2*pi);a.fill();
 for(let k=0;k<60;k++){
   const y=random()*220,x=random()*900;
   a.fillStyle='rgba(255,248,223,'+(.1+.2*random())+')';a.fillRect(x,y,30+125*random(),.4+1.0*random())
 }
 function ridge(centers,y0,y1,colors,jag){
   let prev=centers[0],noise=0;
   a.fillStyle=gradient(y0,y1,colors);a.beginPath();a.moveTo(-1,y1);
   for(let i=1;i<centers.length;i++){
    const next=centers[i];
    const num=Math.floor((next[0]-prev[0])/.9);
    for(let j=0;j<num;j++){
      const v=j/num,u=lerp(prev[0],next[0],v),yy=lerp(prev[1],next[1],v*.62+smooth(v)*.38);
      noise=.86*noise+(random()-.5)*jag;
      a.lineTo(u,yy+noise+1.3*Math.sin(u/5)+1.7*Math.sin(u/12))
    }prev=next
   }
   a.lineTo(901,y1);a.closePath();a.fill()
 }
 ridge([[-2,200],[99,96],[186,162],[260,90],[365,200],[454,136],[497,155],[542,192],[627,222],[725,135],[821,196],[905,80]],90,326,['#93a99c','#eee7c5'],4);
 ridge([[-1,80],[85,137],[124,131],[241,241],[308,212],[376,260],[421,236],[459,179],[504,216],[621,275],[654,250],[758,206],[867,149],[908,144]],114,353,['#5c8479','#c3c7ad','#e8e3c6'],4.4);
 ridge([[-1,142],[89,180],[130,265],[172,246],[242,301],[301,278],[352,321],[410,274],[480,297],[510,327],[566,315],[640,337],[723,262],[799,205],[906,268]],166,355,['#3a6258','#709083','#acc0a7'],5);
 for(let j=0;j<530;j++){
  const y=355+random()*262,x=random()*900;
  a.fillStyle=['#fbf4cf64','#254c462b','#d8e4c67d','#f5e9c967'][j%4];a.fillRect(x,y,4+random()*108,.4+random()*1.4)
 }
 for(let j=0;j<160;j++){
  const y=355+random()*164,x=600+(random()-.5)*(y-320)*1.2;
  a.fillStyle='#fff1b5ae';a.fillRect(x,y,6+random()*25,.6+random()*2.5)
 }
 function pine(x,y,h,col){
  a.strokeStyle=a.fillStyle=col;a.lineWidth=h*.031;a.beginPath();a.moveTo(x,y);a.lineTo(x+1,y-h);a.stroke();
  for(let k=0;k<14;k++){
    const v=k/15, b=y-h+v*h*.85;
    for(const s of [-1,1]){
     const w=s*h*(.025+v*.17)*(.53+random()*.6);
     a.beginPath();a.moveTo(x,b-h*.065);a.lineTo(x+w,b+h*.04);a.lineTo(x+w*.76,b+h*.024);a.lineTo(x+w*1.17,b+h*.074);a.lineTo(x,b+h*.045);a.fill()
    }
  }
 }
 function shore(start,end,y,col,h){
   a.fillStyle=col;a.beginPath();a.moveTo(start,y+2);
   for(let i=0;i<=200;i++){
    const t=i/200,x=lerp(start,end,t),sy=y-h*(1-t)*(1.28+Math.sin(t*17)*.28+(random()-.5)*.14);
    a.lineTo(x,sy);
   }
   a.lineTo(end,y+3);a.fill();
   for(let j=0;j<90;j++){
    const t=random(),x=lerp(start,end,t),sy=y-h*(1-t)*(.96+Math.sin(t*17)*.28);
    pine(x,sy,(.23+random())*(1.3-t)*h,col)
   }
   for(let j=0;j<25;j++){a.fillStyle=col+'65';a.fillRect(lerp(start,end,random()),y+4+random()*14,12+random()*42,1.4)}
 }
 shore(902,559,362,'#385e55',58);shore(-1,374,387,'#264f44',74);
 shore(-4,187,488,'#123f34',50);shore(905,685,553,'#1a4741',47);
 for(let j=0;j<13;j++)pine(20+random()*86,492,102+random()*219,'#153e36');
 for(let j=0;j<6;j++)pine(829+random()*75,556,110+random()*119,'#163f3d');
 ridge([[-1,498],[104,543],[126,532],[247,597],[311,588],[406,633],[650,628],[742,580],[832,562],[902,516]],505,625,['#24493f','#112d29'],7);
 const buf=a.getImageData(0,0,1800,1240);
 for(let k=0;k<buf.data.length;k+=4){
  const d=(random()-.5)*19;
  for(let j=0;j<3;j++)buf.data[k+j]+=d
 }
 a.putImageData(buf,0,0);return layer;
}
const hills=paintHills();
function boat(x,y,t){
 place(x,y+2*Math.sin(2*t),1,0,()=>{
   group(()=>{path('M-76 9 Q3 23 77 7 Q26 35 -76 9','#294839')},.37);
   path('M-83 -10 Q-19 4 84 -10 L61 4 Q9 13 -64 5 Z','#192f29');
   path('M-42 -8 L-26 -81 Q-1 -71 18 -11 Z','#fff3cf');
   path('M-20 -87 Q19 -77 43 -12 L-20 -13 Z','#bf4328');
   line(-23,-101,-23,-5,'#1b312c',2.8);
   path('M-22 -99 L-4 -95 L-22 -90Z','#b83423');
   for(let j=0;j<6;j++){
    const dx=Math.sin(4*t+j);
    line(-40+j*3+dx,14+j*4,20+dx*7,14+j*4,j%2?'#b8633b99':'#fff5c7a5',2.2)
   }
   line(-101,2,-64,2,'#ffeda5',2);line(72,1,93,1,'#ffeda5',2)
 })
}
function landscape(x,y,w,h,t,zoom=0){
 group(()=>{
   clip(x,y,w,h,3);
   const sc=Math.max(w/900,h/620)*(1+.93*zoom);
   const lx=450+11*Math.sin(t*.7),ly=453;
   place(x+w/2,y+h/2,sc,0,()=>{
     c.translate(-450-(lx-450)*zoom,-310-83*zoom);
     c.drawImage(hills,0,0,900,620);
     for(let j=0;j<4;j++){
      const r=8+(j%3)*3;
      const z=324+j*42+t*4;
      const v=117+(j%3)*20-12*Math.sin(t*.7+j*.6);
      place(z,v,r,.13,()=>{
       c.scale(1,.7+.24*Math.sin(3*t+j));
       path('M-1 -.17 Q-.55 -.27 0 .2 Q.4 -.3 1 -.18','#27453e',.172);
      })
     }
     boat(lx,ly,t);
   })
 });
}
function feature(x,y,txt,base,alpha,accent=false){
 group(()=>{
  const k=accent?rust:inkA;
  const width=141;
  line(x,y,x,base,k,2.6);ball(x,y,6,k);ball(x,y,12,'#fffefa',2.4);
  rect(x-width/2,base-37,width,74,3,accent?k:paper);
  serif(txt,x,base+1,42,accent?paper:inkA,{stroke:.55})
 },alpha);
}
function cardA(t,i,s,len){
 const x=121,y=614,w=754,h=564;
 group(()=>{shadow('#77562135',30,15,0);rect(x-9,y-9,w+18,h+18,3,paper)});
 const q=i===4?travel(t,CUES[6][0]-.13,1.25):i===0?.088*travel(s,0,len):0;
 landscape(x,y,w,h,t,q);
 rect(x-9,y-9,w+18,h+18,3,'#a386555e',1.8);
 if(i===0){
   const p=1-travel(s,.64,1.85);
   group(()=>{ball(762,740,71,paper);arc(762,740,62,-pi/2,-pi/2+tau*Math.max(.009,p),rust,5.5);serif('2秒',762,741,47,rust)},.97)
 }
 if(i===1||i===3){
   const fade=i===1?0:travel(t,CUES[4][0]-.28,.51);
   const emphasize=i===3?travel(s,.25,.7):0;
   feature(248,808,'远山',703,1-fade);feature(751,940,'松林',823,1-fade);
   feature(485,954,'小舟',810,1,emphasize>.2);
   if(i===1){
     const a=ein(s/.9);c.save();c.setLineDash([11,14]);
     arc(487,899,175,-pi/2,-pi/2+tau*a,'#fffbd4',4);c.restore()
   }
   if(i===3)group(()=>{c.save();c.setLineDash([810*emphasize,890]);rect(380,903,230,165,4,theme.edge||rust,6);c.restore()},emphasize)
 }
 if(i===4){
   const r=travel(s,.13,.45);
   const width=208+154*q,height=139+134*q,u=CX+8*Math.sin(t*.7)*(1-q),v=974-50*q;
   group(()=>{
    rect(u-width/2-6,v-height/2-6,width+12,height+12,6,paper,6);rect(u-width/2,v-height/2,width,height,3,theme.edge||rust,5);
    const tag=travel(t,CUES[6][0]+.63,.47);
    group(()=>{rect(u-116,v-height/2-83,232,73,4,rust);serif('看这里',u,v-height/2-46,43,paper)},tag)
   },r)
 }
 if(i===5){
   const a=CUES[8][0],pct=t<a?stop(s/(a-starts[i])):stop((t-a)/(DURATION-a));
   group(()=>{
    rect(124,1006,749,172,0,'#142f2dea');
    const col='#fada9e',muted='#6f9388';
    for(let m=0;m<57;m++){
      const x=179+m*11.36,hh=8+54*(.16+.84*Math.sin(m*.27)**2)*(.5+.5*Math.abs(Math.cos(m*3.214)));
      line(x,1051-hh/2,x,1051+hh/2,m/56<pct?col:muted,6)
    }
    const label=t<a?'一  字  一  拍':'声  画  同  步';
    serif(label,CX,1125,51,'#fff9e7');
    group(()=>{clip(239,1085,520*pct,83);serif(label,CX,1125,51,col)})
   });
 }
}
function draw(t,i,s,len){
 const q=reveal(s,-.13,.51),isStep=i>2;
 const caption=['两秒就划走？','视线没有落点','让课件动起来','一页一个重点','镜头跟着讲解','声音对上字幕'][i];
 const sub=isStep?'步骤  '+['一','二','三'][i-3]:'课件设计';
 for(const dir of [-1,1]){
  line(CX+dir*148,358,CX+dir*372,358,goldA,2);ball(CX+dir*148,358,4,goldA);
  place(CX+dir*372,358,1,.785,()=>rect(-5,-5,10,10,0,goldA))
 }
 serif(sub,CX,358,44,rust,{spacing:7,stroke:.55});
 serif(caption,CX,493+11*(1-q),109,inkA,{stroke:1.8,max:760,spacing:5});
 if(i===2){
   for(let j=0;j<3;j++){
     const v=ein((s+.03-j*.22)/.44);
     place(121,608+j*199+14*(1-v),1,0,()=>{
      landscape(0,0,244,172,t,j*.41);
      serif(['一','二','三'][j],317,86,42,rust);line(368,50,368,126,goldA,1.8);
      serif(['删繁就简','拉近镜头','对齐声音'][j],407,88,68,inkA,{align:'left',spacing:4,stroke:1})
     },v)
   }
 }else group(()=>{c.translate(0,14*(1-q));cardA(t,i,s,len)},.78+.22*q)
 for(let j=0;j<3;j++){
  const x=CX+(j-1)*50;
  place(x,1280,1,pi/4,()=>rect(-7,-7,14,14,1,i-3===j?rust:goldA,i-3===j?0:1.7))
 }
 for(const dir of [-1,1])line(CX+dir*92,1280,CX+dir*370,1280,'#ad966b',1.6);
}

 return (t,i,edits)=>{
 theme=edits;
 inkA=edits.ink||'#1e3832';rust=edits.accent||'#a43321';goldA='#9f7e43';
 c.setTransform(1,0,0,1,0,0);c.globalAlpha=1;c.lineCap='round';c.lineJoin='round';
 if(edits.bg){c.fillStyle=edits.bg;c.fillRect(0,0,W,H)}else c.drawImage(stock,0,0);
 draw(t,i,t-starts[i],(starts[i+1]||DURATION)-starts[i]);
 subtitle(t,STYLE);
 return cv;
 };
}

if(style==="B"){
// Freehand stroke order for the labels in this film. Coordinates are pen centrelines.
const STYLE=2,stock=sheet(['#fff','#fcfcf8','#fffffe'],4,39);
let pen='#202837',red='#e13327',navyB='#2359cb',yellow='#ffdc49',grey='#b4c0cf';
const glyph={
 '只':'M22 18L27 55 M23 20L77 15 73 53 M27 54L73 50 M38 66Q29 81 11 89 M62 64Q76 72 87 87',
 '看':'M74 9Q52 15 20 15 M20 29L77 24 M9 43L91 37 M50 16Q43 54 8 70 M35 54L33 91 M35 54L79 49 76 90 M35 66L75 62 M34 79L76 74 M34 91L76 87',
 '秒':'M42 10L13 18 M9 38L44 32 M29 16L25 91 M26 38Q20 56 6 71 M30 47L43 60 M69 9L66 59 57 55 M55 29L44 49 M78 25L92 43 M86 50Q74 80 43 91',
 '先':'M32 11Q28 23 14 39 M27 26L79 21 M51 6L48 47 M9 51L90 44 M37 52Q34 79 9 91 M60 50Q56 80 60 85Q64 91 86 85L91 72',
 '哪':'M8 27L10 66 M9 27L26 25 24 65 M11 62L24 61 M33 17L62 13 58 80Q56 88 46 81 M32 37L59 33 M32 55L59 51 M45 16Q45 67 30 87 M71 17L91 12 80 39Q100 69 79 66 M71 16L69 91',
 '里':'M20 15L22 54 M21 16L80 11 77 53 M22 36L78 32 M22 54L78 49 M50 15L48 84 M17 71L82 65 M8 89L92 83',
 '？':'M24 25C27 1 83 4 74 30C70 46 48 41 48 64 M48 84L49 87',
 '2':'M21 28C24 4 74 1 73 27C73 47 40 65 21 86L81 82',
 '3':'M21 17Q45 10 74 12L44 44C94 30 87 88 44 87Q25 87 18 76',
 '要':'M10 15L88 10 M37 14L36 44 M61 14L59 42 M17 27L19 47 M18 28L83 23 81 45 M19 47L81 42 M44 48L30 68Q60 72 84 90 M70 58Q56 86 13 91 M8 62L92 56',
 '步':'M50 7L48 41 M51 24L79 20 M26 20L25 43 M8 45L91 38 M51 45L49 71 38 67 M30 53L12 70 M77 49Q66 79 19 91',
 '留':'M44 8L17 16 15 40 41 31 M34 23L45 35 M52 14L86 10 81 38 72 34 M66 16Q63 31 49 42 M21 52L22 91 M22 52L82 47 79 90 M24 71L80 66 M51 52L50 87 M22 90L79 86',
 '重':'M74 8L20 15 M9 28L90 22 M21 38L23 64 M21 38L80 33 77 63 M24 52L77 47 M24 65L77 60 M49 14L48 86 M16 77L81 71 M8 90L92 85',
 '点':'M47 7L45 41 M48 24L80 19 M20 43L23 67 M22 43L79 38 75 65 M24 66L76 62 M20 75L10 89 M39 76L40 90 M58 75L64 88 M77 72L90 85',
 '拉':'M8 32L40 26 M26 9L23 86 13 81 M8 63L39 46 M58 8L65 22 M43 33L88 27 M48 45L57 69 M79 40L64 83 M36 87L92 81',
 '近':'M84 10Q69 17 44 18Q45 56 31 69 M45 38L92 33 M68 38L65 75 M15 12L27 25 M9 44L28 39 20 75 M7 87Q19 71 39 82Q57 90 93 86',
 '镜':'M25 8L8 31 M18 21L38 19 M15 38L37 34 M8 56L38 52 M25 36L21 86 38 72 M62 6L68 15 M43 21L88 16 M51 25L55 33 M78 22L71 33 M40 37L92 32 M48 44L49 68 M48 44L85 40 83 65 M51 56L83 52 M50 66L83 63 M59 69Q55 85 37 92 M72 67L71 82Q72 92 90 85L93 78',
 '头':'M28 10L41 22 M17 30L31 43 M9 58L91 51 M60 8Q60 72 12 92 M55 62Q77 72 89 87',
 '声':'M15 19L85 14 M50 6L49 33 M24 36L78 30 M23 49L81 43 79 69 M52 48L50 66 M22 70L78 65 M22 49Q25 78 9 91',
 '画':'M10 16L89 10 M33 30L34 68 M34 30L69 26 66 68 M35 50L67 44 M51 30L50 65 M34 69L67 65 M15 33L15 88 85 83 M86 27L85 89',
 '同':'M13 14L12 90 M14 15L88 10 84 89 70 83 M26 33L75 29 M32 47L34 72 M33 47L68 44 66 71 M34 71L66 68',
 '图':'M12 13L13 91 M13 14L90 10 86 89 M40 23L26 40 M39 29L68 25Q57 43 25 56 M35 35Q54 43 77 50 M43 52L58 57 M37 66L59 74 M13 89L87 85',
 '字':'M44 8L54 18 M16 26L11 44 M16 27L91 21 84 37 M30 44L69 40 49 57Q64 86 46 92L35 87 M9 67L91 60',
 'P':'M22 88L22 13C90 1 90 57 23 55',
 'T':'M11 16L87 12 M51 15L46 89',
 '1':'M26 35L53 13 49 87 M27 88L71 86',
 '一':'M9 54Q48 50 92 46',
 '二':'M22 31L77 26 M8 78Q41 73 92 70',
 '三':'M17 20L81 13 M24 51L73 46 M8 83Q53 78 92 75'
};
const cache=new Map();
let tip=null;
function stroke(d,ratio,col=pen,width=8){
 if(ratio<=0)return;
 let entry=cache.get(d);
 if(!entry){
  const path=document.createElementNS('http://www.w3.org/2000/svg','path');path.setAttribute('d',d);
  entry={p:path,line:new Path2D(d),length:path.getTotalLength()};cache.set(d,entry)
 }
 group(()=>{
   c.lineWidth=width;c.strokeStyle=col;
   if(ratio<1){
     const length=entry.length*ratio;c.setLineDash([length,entry.length+100]);
     const pos=c.getTransform().transformPoint(entry.p.getPointAtLength(length));
     tip={x:pos.x,y:pos.y,col}
   }
   c.stroke(entry.line)
 })
}
function script(str,x,y,sz,p,col=pen,tilt=-.023){
 const step=sz*1.02;
 place(x,y,1,tilt,()=>{
   Array.from(str).forEach((ch,j)=>{
    const amount=stop(p*str.length-j);if(!amount)return;
    const strokes=glyph[ch].match(/M[^M]+/g);
    place((j-str.length/2)*step+sz*.01,-sz*.5+Math.sin(j*5)*sz*.055,sz/100,.045*Math.sin(j*2.7+.7),()=>{
      strokes.forEach((d,k)=>stroke(d,amount*strokes.length-k,col,strokes.length>11?6.1:strokes.length>7?7:8.8))
    })
   })
 })
}
function oval(x,y,w,h,q,col=red,sz=8){
 place(x,y,1,-.075,()=>{
   stroke('M'+(.48*w)+' '+(-.87*h)+' C'+(-.7*w)+' '+(-1.38*h)+' '+(-1.25*w)+' '+(-.25*h)+' '+(-.94*w)+' '+(.4*h)+' C'+(-.52*w)+' '+(1.46*h)+' '+(.89*w)+' '+(1.07*h)+' '+w+' '+(.14*h)+' Q'+(1.11*w)+' '+(-.91*h)+' '+(.04*w)+' '+(-h),q,col,sz)
 })
}
function marker(x,y,col){
 place(x,y,.96,.6,()=>{
  group(()=>{shadow('#18203240',13,8);rect(6,-17,149,36,8,'#fff')});
  path('M0 -2L18 -14 26 -14 26 14 18 14 0 3Z',col);
  rect(22,-18,127,36,6,'#fafafb');rect(22,-18,127,36,6,'#324058',2.7);
  rect(26,-17,16,34,1,col);rect(139,-17,22,34,5,col);
  line(54,8,126,8,'#c0c4cd',4);line(84,-5,124,-5,col,5)
 })
}
function face(x,y,k,p,t,happy){
 place(x,y,k,-.055,()=>{
   stroke('M-99 7C-111 -108 -30 -124 33 -112Q108 -98 109 -17C158 -32 140 32 109 29C94 115 -47 119 -82 50C-120 65 -150 -10 -99 7',p*2.3,pen,9);
   stroke('M-101 2L-115 -41 -95 -42 -110 -83 -82 -75Q-86 -127 -50 -126L-52 -152 -13 -134Q26 -180 33 -134Q114 -164 105 -54L91 -36 72 -77 48 -58 43 -85Q7 -39 -30 -62L-29 -81 -77 -51 -82 -8',p*3-.9,pen,10);
   stroke('M-31 98L-35 132Q-106 147 -121 206 M41 97L50 126Q129 127 142 204 M-35 132Q12 181 50 126',p*3-1.55,pen,9);
   group(()=>{
    const shift=happy?0:12*Math.sin(t*5);
    if(happy){path('M-58 -4Q-41 -28 -20 -4 M26 -4Q46 -29 65 -4',pen,9);path('M-22 37Q7 89 48 29Z',pen,7)}
    else{
      line(-61,-27,-31,-33,pen,8);line(35,-39,63,-30,pen,8);
      for(const xx of [-42,48]){ball(xx,3,21,'#fff');ball(xx,3,21,pen,6);ball(xx+shift,4,8,pen)}
      path('M-16 63Q5 41 32 60',pen,8)
    }
    line(-74,32,-52,28,'#ff9186',11);line(59,27,78,24,'#ff9186',11)
   },stop(p*4-3));
 })
}
function scribbleCard(x,y,k,a,p,content){
 place(x,y,k,a,()=>{
  group(()=>path('M-175 -118L172 -125 179 123 -176 120Z','#fff'),stop(p*4));
  stroke('M-176 121Q-185 -8 -176 -119Q-24 -129 174 -124L180 120Q2 126 -180 120',p*2,pen,7);
  if(content===0){
   script('PPT',0,-53,75,p*2.4-.8,navyB);
   for(let j=0;j<3;j++)stroke('M-129 '+(11+j*31)+'L'+[129,72,120][j]+' '+(7+j*31),p*3-1.5-j*.24,pen,9);
  }else{
   stroke('M-128 70L-53 -31 4 39 52 -8 128 69Z',p*2-.65,navyB,8);
   stroke('M88 -68C93 -112 156 -86 135 -58Q109 -26 88 -68',p*2-1,red,7);
  }
 })
}
function block(x,y,k,r,p,active=false){
 place(x,y,k,r,()=>{
  stroke('M-120 -95L117 -99Q128 -23 119 94L-117 96Q-126 4 -120 -94',p*2,pen,7.5);
  if(active){
    stroke('M-80 4L-32 50 74 -50',p*2-1,navyB,16)
  }else for(let j=0;j<3;j++)stroke('M-71 '+(-35+j*38)+'L'+[71,45,66][j]+' '+(-39+j*38),p*2-.7-.15*j,grey,13)
 })
}
function stripe(x,y,q,width=362){
 place(x,y,1,-.035,()=>{
  stroke('M-'+width+' 0Q-69 8 '+width+' -3',q,pen,4)
 })
}
function draw(t,i,s,len){
 tip=null;
 const heading=['只看2秒？','先看哪里？','只要3步','只留重点','拉近镜头','声画同步'][i];
 const head=i===0?stop((s+.34)/1.04):stop((s+.095)/Math.min(.88,len*.32));
 const intro= i<3, start=intro?0:1;
 const headX=CX+(intro?0:60);
 if(!intro){
  script(''+(i-2),201,444,102,stop((s+.11)/.18),red);
  oval(201,445,69,72,stop((s+.03)/.25),red,6)
 }
 if(i===2||i===3||i===5){
  const hl=travel(s,.7,.38);
  group(()=>{line(headX+8,481,headX+8+230*hl,472,yellow,45)},hl*.78)
 }
 script(heading,headX,448,116,head,pen);
 if(i===0)oval(CX+60,443,130,88,stop((s-.87)/.39),theme.edge||red,8);
 if(i===1)stroke('M461 537Q587 524 741 529 M617 545L714 539',stop((s-.68)/.28),theme.line||red,8);
 if(i===4)stroke('M345 533Q519 522 750 523',stop((s-.59)/.33),theme.line||navyB,8);
 if(i===0){
   const u=travel(s,len*.59,len*.24);
   group(()=>{
     clip(108,569,785,695,4);
     scribbleCard(543-794*u,821-69*u,1.41,-.059-u*.29,stop((s-.49)/.91),0);
     group(()=>{path('M662 957Q752 924 797 829 M797 829L754 838M797 829L801 877',red,10)},travel(s,1.45,.4)*(1-u));
     if(u)scribbleCard(548+751*(1-u),806+89*(1-u),1.31,.07+.13*(1-u),1,1)
   });
   face(281,1090,.84,stop((s-1.28)/.77),t,false);
   stroke('M143 933L116 914 M185 905L166 860 M234 887L241 839',stop((s-1.99)/.36),red,9);
   if(u>.4)stroke('M480 1096Q663 1130 813 1040L767 1036 M813 1040L798 1087',stop((u-.4)/.59),navyB,9)
 }
 if(i===1){
   face(CX,1051,1.01,stop((s-.29)/.64),t,false);
   for(let j=0;j<3;j++){
    const pos=j===0?[244,747,-.094]:j===1?[487,676,.025]:[741,752,.131];
    block(pos[0],pos[1],.81,pos[2],stop((s-.67-j*.15)/.39),false);
    const lines=['M381 980Q249 985 240 860 M208 894L240 860 266 890','M510 869Q546 799 494 769 M481 817L494 769 544 781','M624 987Q776 988 752 858 M731 892L752 858 794 876'];
    stroke(lines[j],stop((s-1.23-j*.22)/.42),navyB,8)
   }
   script('？',684,1099,86,stop((s-1.86)/.28),red)
 }
 if(i===2){
   for(let j=0;j<3;j++){
    const q=stop((s-.39-j*.34)/.41);
    script(''+(j+1),226,683+j*213,91,q*1.6,red);
    oval(225,684+j*213,65,66,q*1.7-.3,red,6);
    script(['留重点','拉近镜头','声画同步'][j],540,679+j*213,89,q,pen);
    if(j<2)stroke('M223 '+(765+j*213)+'L222 '+(806+j*213),q*1.6-.6,grey,6)
   }
 }
 if(i===3){
   const when=CUES[4][0]-starts[3];
   const zoom=travel(s,when+.23,.83);
   const fade=1-travel(s,when+.37,.42);
   group(()=>{
    for(let j=0;j<2;j++){
      const xx=229+535*j;
      block(xx,851, .79, j?.11:-.13,stop((s-.3-j*.2)/.33));
      place(xx,850,.89,-.11,()=>stroke('M-92 -86Q-7 -1 103 91 M-96 75L87 -83',stop((s-when+.12-j*.21)/.36),red,12))
    }
   },fade);
   const sz=1.05+zoom*.51;
   block(CX,852,sz,-.026,stop((s-.82)/.49),true);
   oval(CX,853,176*sz,151*sz,stop((s-1.32)/.67),theme.edge||red,8);
   if(zoom>.2){stroke('M178 796L118 766 M187 733L151 675 M775 708L827 645 M812 772L879 739',zoom,navyB,9)}
 }
 if(i===4){
   const at=CUES[6][0]-starts[4],u=travel(s,at+.035,1.19);
   group(()=>{
    clip(106,584,790,642,18);
    place(CX-156*u,916-12*u,1+u*.91,0,()=>{
     stroke('M-330 -246L321 -247 325 235 -326 242Z',stop((s-.12)/.66),pen,6);
     group(()=>{
      block(-177,-106,.8,-.01,stop((s-.47)/.27));
      block(-169,83,.8,.02,stop((s-.73)/.28))
     },1-travel(u,.06,.49));
     scribbleCard(92,0,.88,-.046,stop((s-.61)/.78),1);
     oval(93,0,186,148,stop((s-at-.45)/.79),theme.edge||red,6)
    })
   });
   group(()=>{path('M157 1139Q198 1114 258 1048 L219 1055 M258 1048L263 1093',navyB,9)},1-u)
 }
 if(i===5){
   const when=CUES[8][0]-starts[5];
   const p=travel(s,.3,Math.max(.96,when-.58));
   for(let m=0;m<34;m++){
    const x=149+20.2*m,h=20+90*Math.abs(Math.sin(m*2.527))*Math.abs(Math.cos(m*.25));
    stroke('M'+x+' '+(708-h*.5)+'L'+(x-2)+' '+(708+h*.5),stop((s-.14-.024*m)/.09),navyB,9)
   }
   for(let j=0;j<3;j++)place(233+j*223+74*(1-p),889+.06*j,1,0,()=>{
    stroke('M-83 -44L87 -40 83 41 -84 44Z',stop((s-.66-j*.17)/.24),pen,7);
    stroke('M-54 2L47 -2',stop((s-.86-j*.17)/.11),pen,10)
   });
   const tx=143+p*67+stop((s-.84)/(len-.94))*551;
   group(()=>{line(tx,607,tx,954,red,7);ball(tx,611,12,red)},travel(s,.72,.21));
   const a=reveal(s,when-.47,.48);
   face(454,1112,.69,a,t,true);
   stroke('M611 1107L655 1151 753 1034',stop((s-when)/.46),red,15);
 }
 if(tip&&tip.x<892&&tip.x>100&&tip.y>307&&tip.y<1240){if(tip.x>774){group(()=>{c.translate(tip.x,tip.y);c.scale(-1,1);marker(0,0,tip.col)})}else marker(tip.x,tip.y,tip.col)}
}

 return (t,i,edits)=>{
 theme=edits;
 pen=edits.ink||'#202837';red=edits.accent||'#e13327';navyB=edits.accent||'#2359cb';
 c.setTransform(1,0,0,1,0,0);c.globalAlpha=1;c.lineCap='round';c.lineJoin='round';
 if(edits.bg){c.fillStyle=edits.bg;c.fillRect(0,0,W,H)}else c.drawImage(stock,0,0);
 draw(t,i,t-starts[i],(starts[i+1]||DURATION)-starts[i]);
 subtitle(t,STYLE);
 return cv;
 };
}
}
