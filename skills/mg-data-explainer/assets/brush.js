'use strict';
const ctx=document.querySelector('canvas').getContext('2d',{alpha:false,willReadFrequently:true});
const {cues,duration}=DATA, at=cues.map(c=>c.start);
const X=516, PI=Math.PI, tau=PI*2, ice='#eff8ff', blue='#48f4d6', apricot='#ffab6a', faint='#a7bccd', ink='#080e17';
const zh=STYLE.font+', '+'"PingFang SC","Heiti SC","Hiragino Sans GB","Microsoft YaHei","Noto Sans CJK SC",sans-serif';
const face='"Helvetica Neue","Arial",sans-serif';
const sat=n=>Math.max(0,Math.min(1,n)),mix=(a,b,k)=>a+(b-a)*k;
const out=u=>1-(1-sat(u))**3, soft=u=>(1-Math.cos(PI*sat(u)))/2;
const ease=(t,a,d)=>soft((t-a)/d);
const rgba=(v,p)=>'rgba('+[1,3,5].map(k=>parseInt(v.slice(k,k+2),16)).join(',')+','+sat(p)+')';
function on(alpha,fun){if(alpha<.001)return;ctx.save();ctx.globalAlpha*=sat(alpha);fun();ctx.restore()}
function move(x,y,scale,fun){ctx.save();ctx.translate(x,y);ctx.scale(scale,scale);fun();ctx.restore()}
function path(ps,col,width=2,dash=[]){
  ctx.beginPath();ps.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));
  ctx.strokeStyle=col;ctx.lineWidth=width;ctx.lineCap='round';ctx.lineJoin='round';ctx.setLineDash(dash);ctx.stroke();ctx.setLineDash([]);
}
function line(x,y,u,v,c,w=2,d){path([[x,y],[u,v]],c,w,d)}
function box(x,y,w,h,r,c,s=0){ctx.beginPath();ctx.roundRect(x,y,w,h,r);if(s){ctx.strokeStyle=c;ctx.lineWidth=s;ctx.stroke()}else{ctx.fillStyle=c;ctx.fill()}}
function dot(x,y,r,c){ctx.fillStyle=c;ctx.beginPath();ctx.arc(x,y,r,0,tau);ctx.fill()}
function arc(x,y,r,a,b,c,w,cap='round'){ctx.beginPath();ctx.arc(x,y,r,a,b);ctx.strokeStyle=c;ctx.lineWidth=w;ctx.lineCap=cap;ctx.stroke()}
function glow(x,y,r,c,p){let g=ctx.createRadialGradient(x,y,0,x,y,r);g.addColorStop(0,rgba(c,p));g.addColorStop(.45,rgba(c,p*.4));g.addColorStop(1,rgba(c,0));ctx.fillStyle=g;ctx.fillRect(x-r,y-r,2*r,2*r)}
function grad(x,y,u,v,...stops){const g=ctx.createLinearGradient(x,y,u,v);stops.forEach((s,i)=>g.addColorStop(i/(stops.length-1),s));return g}
function type(s,x,y,size,col=ice,w=600,font=zh,align='center',tracking=0,max=778){
  ctx.save();ctx.font=w+' '+size+'px '+font;ctx.textAlign=align;ctx.textBaseline='alphabetic';ctx.letterSpacing=tracking+'px';ctx.fillStyle=col;
  let m=ctx.measureText(String(s)),h=m.actualBoundingBoxAscent,b=m.actualBoundingBoxDescent;
  let base=y+(h-b)/2;
  if(font===face)base=y+size*.35;
  let width=Math.min(max,m.width),l=x-(align==='center'?width*.5:align==='right'?width:0);
  if(window.trackBounds){let T=ctx.getTransform();window.trackBounds.push([String(s),l*T.a+T.e,(base-h)*T.d+T.f,(l+width)*T.a+T.e,(base+b)*T.d+T.f])}
  ctx.fillText(String(s),x,base,max);ctx.restore();
}
