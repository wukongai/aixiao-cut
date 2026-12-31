const Rad=PI/180;
const pos=BANDS.map(([lat,lon])=>[Math.sin(lat*Rad),Math.cos(lat*Rad),lon.map(x=>[Math.sin(Rad*x),Math.cos(Rad*x)])]);
function world(t,year){
 const spin=Rad*(110-2.7*t-1.65*(year-S.rows[0][0])),tilt=Rad*(23+Math.cos(t*.14)*6);
 const z0=Math.cos(spin),x0=Math.sin(spin),h0=Math.sin(tilt),v0=Math.cos(tilt);
 let r=344+11*Math.cos(t*.48),x=808+Math.cos(.16*t)*32,y=338;
 function point(a,b){
   const d=a*Rad-spin,sb=Math.sin(b*Rad),cb=Math.cos(b*Rad),ss=cb*Math.cos(d);
   return [x+r*cb*Math.sin(d),y+r*(ss*h0-v0*sb),ss*v0+h0*sb]
 }
 glow(x,y,r*1.56,'#3886bc',.25);
 arc(x,y,r+1,0,tau,'#274964',3.5);arc(x,y,r+16,0,tau,rgba('#5791b5',.25),1.4);
 arc(x,y,r+8,PI,PI*1.79,grad(x-r,y,x+r,y,'#163456','#95cdf9','#2c7193'),1.2);
 const a=ctx.createRadialGradient(x+40,y+58,12,x,y,r);
 a.addColorStop(0,'#061524');a.addColorStop(.86,'#0b243b');a.addColorStop(.988,'#18446b');a.addColorStop(1,'#3c779f');
 dot(x,y,r,a);
 ctx.save();ctx.beginPath();ctx.arc(x,y,r,0,tau);ctx.clip();
 ctx.lineWidth=1.25;ctx.strokeStyle='rgba(143,193,224,.16)';
 for(let i=-180;i<180;i+=15){
   ctx.beginPath();
   for(let j=-90;j<91;j+=3){let [u,v,w]=point(i,j);if(w<0)continue;ctx.lineTo(u,v)}
   ctx.stroke()
 }
 for(let i=-75;i<=75;i+=15){
   ctx.beginPath();let pen=false;
   for(let j=-180;j<=180;j+=3){let [u,v,w]=point(j,i);if(w<0){pen=false;continue}
   if(!pen)ctx.moveTo(u,v);else ctx.lineTo(u,v);pen=true}ctx.stroke()
 }
 ctx.fillStyle='#76b7e0';ctx.beginPath();
 for(const [lat,cb,pts] of pos){
    for(const [sn,cs] of pts){
      const w=cb*(cs*z0+sn*x0),depth=v0*w+h0*lat;
      if(depth<.075)continue;
      const u=x+r*cb*(sn*z0-cs*x0),v=y+r*(h0*w-v0*lat),d=1.1+1.23*depth;
      ctx.moveTo(u+d,v);ctx.arc(u,v,d,0,tau);
    }
 }
 ctx.fill();
 ctx.restore();
 const locations={中国:[116.4,39.9],日本:[139.7,35.7],德国:[13.41,52.52],英国:[-.12,51.5],法国:[2.35,48.8],美国:[-77,38.9],印度:[77.2,28.6]};
 const spots=S.labels.map(x=>locations[x]).filter(Boolean);
 for(let i=1;i<spots.length;i++){
   let [ox,oy,oz]=point(...spots[0]),[u,v,w]=point(...spots[i]);
   if(oz<=.1||w<.1)continue;
   on(Math.min(oz,w)*1.75,()=>{
     let cx=(ox+u)/2,cy=Math.min(oy,v)-70-11*i;
     ctx.beginPath();ctx.moveTo(u,v);ctx.quadraticCurveTo(cx,cy,ox,oy);ctx.lineWidth=1.4;ctx.strokeStyle=rgba('#80d3ff',.55);ctx.stroke();
     let p=(t*.22+i*.17)%1;
     dot(u*(1-p)**2+cx*2*p*(1-p)+ox*p*p,v*(1-p)**2+cy*2*p*(1-p)+oy*p*p,2.6,ice)
   });
 }
 spots.forEach((s,i)=>{let [u,v,w]=point(...s);if(w<0)return;
    on(sat(w*2),()=>{glow(u,v,22,i?gold:red,.7);dot(u,v,i?3.4:5,i?gold:red);dot(u,v,i?1.4:2.4,ice);
      if(!i){let p=(t*.9)%1;arc(u,v,5+p*24,0,tau,rgba(red,1-p),2.8)}})
 });
}
const staticSky=document.createElement('canvas');staticSky.width=1080;staticSky.height=1920;
(function(){
 let b=staticSky.getContext('2d',{willReadFrequently:true});
 let g=b.createLinearGradient(0,0,500,1920);
 g.addColorStop(0,P.bg);g.addColorStop(.47,P.bg);g.addColorStop(1,shade(P.bg,.45));
 b.fillStyle=g;b.fillRect(0,0,1080,1920);
 let seed=137;
 function rnd(){seed=(Math.imul(1664525,seed)+1013904223)>>>0;return seed/4294967296}
 for(let i=0;i<800;i++){let x=rnd()*1080,y=rnd()*720,s=rnd()*2.4;
   b.fillStyle=rgba('#e3f9ff',rnd()*.43);b.fillRect(x,y,s,s)}
 for(let i=0;i<125;i++){
   let x=i*10,y=1550+Math.sin(i*.09)*66+Math.sin(i*.18)*37+rnd()*53,l=rnd()*41;
   b.fillStyle=rgba('#27759a',.04+rnd()*.1);b.fillRect(x,y,6,l);b.fillRect(x+2.25,y-7-rnd()*13,1.5,l+37)
 }
 let q=b.getImageData(0,0,1080,1920);
 for(let i=0;i<q.data.length;i+=4){let d=(rnd()-.5)*4;for(let j=0;j<3;j++)q.data[i+j]+=d}
 b.putImageData(q,0,0)
})();
function backdrop(t,y){
  ctx.drawImage(staticSky,0,0);
  if(S.globe)on(.65,()=>world(t,y));
  box(0,0,1080,700,0,grad(0,0,0,700,P.bg+'36',P.bg+'0c',P.bg+'41',P.bg+'db',P.bg));
  box(0,0,1080,680,0,grad(0,0,1080,0,P.bg+'77',P.bg+'33',P.bg+'00'));
  glow(50,1200,800,'#174c69',.13);
  for(let i=0;i<3;i++){
    let col=rgba('#35688a',.2-i*.045);
    ctx.beginPath();
    for(let j=-1;j<110;j++){
       let u=j*10,v=1730+54*i+Math.sin(j*.08+t*.23+i*.9)*56+Math.sin(j*.19-t*.31)*26;
       ctx.lineTo(u,v)
    }
    ctx.strokeStyle=col;ctx.lineWidth=1.7;ctx.stroke();
  }
}
function star(cx,cy,r,ang){
 ctx.beginPath();
 for(let k=0;k<10;k++){const a=ang+k*PI/5,d=k%2?r*.382:r;ctx.lineTo(cx+d*Math.cos(a),cy+d*Math.sin(a))}
 ctx.closePath();ctx.fillStyle='#ffdc42';ctx.fill();
}
function flag(i,x,y,w=60) {
 const id=['中国','日本','德国','英国','法国'].indexOf(S.labels[i]);
 if(id<0){dot(x,y,w*.32,col[i]);dot(x,y,w*.12,fg);return}
 move(x,y,w/60,()=>{
   const h=id===3?30:id===2?36:40;
   const f=(x0,y0,width,height,c)=>{ctx.fillStyle=c;ctx.fillRect(x0,y0,width,height)};
   ctx.save();ctx.beginPath();ctx.roundRect(-30,-h/2,60,h,2.5);ctx.clip();
   f(-30,-h/2,60,h,'#fff');
   if(id===0){
    f(-30,-20,60,40,'#ee2624');star(-20,-10,6,-PI/2);
    [[-10,-16],[-6,-12],[-6,-6],[-10,-2]].forEach(([x,y])=>star(x,y,2,Math.atan2(-10-y,-20-x)))
   }else if(id===1){dot(0,0,12,'#bc002d')}
   else if(id===2){f(-30,-18,60,12,'#080a0c');f(-30,-6,60,12,'#df1a26');f(-30,6,60,12,'#fecd03')}
   else if(id===3){
     f(-30,-15,60,30,'#153779');
     line(-30,-15,30,15,'#fff',6);line(-30,15,30,-15,'#fff',6);
     line(-30,-14,0,1,'#c22136',2);line(0,-1,30,14,'#c22136',2);
     line(-30,16,0,1,'#c22136',2);line(0,-1,30,-16,'#c22136',2);
     f(-5,-15,10,30,'#fff');f(-30,-5,60,10,'#fff');
     f(-3,-15,6,30,'#c22136');f(-30,-3,60,6,'#c22136')
   }else{f(-30,-20,20,40,'#173d89');f(10,-20,20,40,'#ee3143')}
   ctx.restore();box(-30,-h/2,60,h,2.5,rgba(ice,.4),1.2)
 })
}
