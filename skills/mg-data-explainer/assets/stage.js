'use strict';
const S=DATA.story, P=STYLE.palette, wide=STYLE.ratio==='16:9', dark=STYLE.code==='A', icons=DATA.scene_type==='explain';
const W=wide?1920:1080,H=wide?1080:1920;
let red=P.accent,fg=P.ink,gold=P.gold,bg=P.bg,mist=P.muted,col=[red,...P.colors],scene=0,speed=1;
const shade=(c,n)=>'#'+[1,3,5].map(k=>Math.min(255,Math.round(parseInt(c.slice(k,k+2),16)*n)).toString(16).padStart(2,'0')).join('');
const light=c=>[1,3,5].reduce((a,x,i)=>a+[.21,.72,.07][i]*parseInt(c.slice(x,x+2),16),0)>153;
const contrast=c=>light(c)?'#132434':'#fffefa';
const num=(n,d=2)=>Number(n.toFixed(d)).toLocaleString('en-US',{maximumFractionDigits:d});
const active=(t,a,b,w=.3)=>ease(t,a,w)*(1-ease(t,b-w,w));
const t0=x=>at[Math.min(at.length-1,Math.max(0,Math.floor(x)-1))]+(x%1)*(cues[Math.max(0,Math.floor(x)-1)].end-at[Math.max(0,Math.floor(x)-1)]);
const beat=(name,f)=>t0(S.beats?.[name]||Math.max(1,Math.min(at.length,f)));
const go=(t,start,d)=>ease(t,start,Math.max(.05,d/speed));
const number=(s,x,y,size,c=fg,align='right',w=700,max=435)=>type(s,x,y,size,c,w,face,align,-1.4,max);
function polygon(ps,c,stroke,width=2){
 ctx.beginPath();ps.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.closePath();
 if(c){ctx.fillStyle=c;ctx.fill()}if(stroke){ctx.lineWidth=width;ctx.strokeStyle=stroke;ctx.lineJoin='round';ctx.stroke()}
}
function arrow(a,b,c,w=5,p=1){
 if(p<=0)return;
 const [x,y]=a,u=mix(x,b[0],p),v=mix(y,b[1],p),ang=Math.atan2(v-y,u-x);
 line(x,y,u,v,c,w);
 move(u,v,1,()=>{ctx.rotate(ang);path([[-14,-11],[0,0],[-14,11]],c,w)})
}
function paper(t){
 box(0,0,W,H,0,bg);
 if(icons){
   const g=ctx.createLinearGradient(0,0,0,H);g.addColorStop(0,rgba(gold,.09));g.addColorStop(.6,rgba(gold,.008));g.addColorStop(1,rgba(red,.055));box(0,0,W,H,0,g);
   for(let j=-1;j<=H/40;j++)for(let i=0;i<W/40;i++)dot(40*i,40*j+10+(t*2)%40,1.6,rgba(mist,.18));
 }else{
   for(let i=0;i<=W;i+=42)line(i,0,i,H,rgba(fg,.03),1.2);
   for(let i=0;i<=H;i+=42)line(0,i,W,i,rgba(fg,.032),1.2);
   for(let i=0;i<3;i++)path(Array.from({length:160},(_,j)=>[j*14,H*.90+Math.sin(j*.08+i*.2+t*.2)*47+i*19+Math.cos(j*.2+t*.3)*22]),rgba(red,.10),1.8)
 }
}
function frame(t,y){
 const local=STYLE.local[scene+1]||{};
 fg=local.ink||P.ink;red=local.accent||P.accent;gold=local.gold||P.gold;bg=local.bg||P.bg;
 if(local.bg&&light(bg)===light(fg))fg=contrast(bg);
 mist=local.bg?fg:P.muted;col=[red,...P.colors];speed=local.speed||STYLE.speed;
 if(dark&&P.bg===bg&&S.kind==='series'&&!light(bg)){
   if(wide){
     box(0,0,W,H,0,bg);move(-194,-192,1.04,()=>backdrop(t,y));
     box(0,0,1100,H,0,grad(0,0,950,0,rgba(bg,.12),rgba(bg,.06),bg))
   }else backdrop(t,y)
 }else paper(t);
 if(wide)line(791,206,791,736,rgba(mist,.27),2);
}
function header(title,small,big,fact,label,color=red,sub=''){
 if(wide){
   box(184,207,9,39,2,red);type(title,214,225,42,fg,670,zh,'left',.6,515);
   type(small,186,297,31,mist,550,zh,'left',.4,535);
   type(big,178,414,119,fg,700,zh,'left',-3,555);
   type(fact,184,561,76,color,690,zh,'left',-1,548);
   type(label,186,646,40,fg,570,zh,'left',.4,539);
   if(sub)type(sub,486,448,36,mist,530,zh,'left',.2,92);
 }else{
   if(!dark&&!icons){line(118,301,901,301,fg,3);line(118,310,901,310,fg,1)}
   box(123,icons?320:328,10,37,2,red);
   type(title,152,346,38,fg,650,zh,'left',.5,473);
   type(small,898,346,30,mist,590,zh,'right',.3,247);
   type(big,110,479,sub?163:104,fg,700,zh,'left',-4,sub?381:450);
   if(sub)type(sub,503,532,39,mist,600,zh,'left',0,42);
   type(fact,897,457,63,color,690,zh,'right',-.8,323);
   type(label,897,531,31,fg,560,zh,'right',.35,326);
   line(123,592,898,592,grad(123,0,898,0,rgba(mist,.70),rgba(mist,.20)),1.8)
 }
}
function plot(draw){
 if(wide)move(854,-278,.756,draw);else draw()
}
function footer(t){
 const c=cues[scene], x=wide?908:510;
 if(S.source)type(S.source,x,wide?769:1364,wide?26:27,mist,510,zh,'center',.45,wide?1210:788);
 type(c.text,x,wide?814:1440,wide?41:47,fg,630,zh,'center',.54,wide?1360:785)
}
function paint(t){
 t=Math.min(duration-.00001,Math.max(0,t));
 scene=Math.max(0,cues.findIndex(c=>t<c.end));
 ctx.save();
 const cue=cues[scene],rate=STYLE.local[scene+1]?.speed||STYLE.speed;
 if(rate!==1){
   const frac=(t-cue.start)/(cue.end-cue.start);
   t=cue.start+(cue.end-cue.start)*(1-Math.pow(1-frac,rate))
 }
 const time=S.kind==='series'?dataTime(t):0;
 frame(t,time);
 if(S.kind==='series')series(t,time);
 else if(S.kind==='pair')comparison(t);
 else if(S.kind==='dissect')dissect(t);
 else if(S.kind==='conversion')convert(t);
 else chain(t);
 footer(t);
 ctx.restore()
}
const timeline={
 _t:0,pause(){return this},play(){return this},timeScale(){return this},
 seek(t){this._t=Number(t)||0;paint(this._t);return this},duration(){return duration},
 totalDuration(){return duration},time(t){return t===undefined?this._t:this.seek(t)},totalTime(t){return this.time(t)}
};
