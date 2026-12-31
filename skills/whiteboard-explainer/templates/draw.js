// Vector ink. Each stroke follows its own arc length; one seek is independent of all others.
let ink='#193142',blue=D.accent,red='#D94B26',weight=1;
const inserts={};
for(const [key,edit] of Object.entries(D.edits||{})){
 if(!edit.image)continue;
 const img=new Image();img.src=edit.image;img.hidden=true;root.append(img);inserts[key]=img;
}
const ochre='#F0AC23',sage='#249479';
const rad=Math.PI*2, cache=new Map(), byBoard=[];
for(const item of D.parts)(byBoard[item.board]??=[]).push(item);
function circle(x,y,r,a=-1.6,b=rad-1.6){
 return Array.from({length:56},(_,i)=>[x+r*Math.cos(a+(b-a)*i/55),y+r*Math.sin(a+(b-a)*i/55)])
}
function sketch(name){
 const paths=[];
 const pen=(p,c=ink,w=6)=>paths.push([p,c,w]);
 const line=(a,b,c,d,col,w)=>pen([[a,b],[c,d]],col,w);
 const ring=(x,y,r,c,w)=>pen(circle(x,y,r),c,w);
 const arrow=(x,y,a,b,c)=>{line(x,y,a,b,c,6);const q=Math.atan2(b-y,a-x);pen([[a-16*Math.cos(q-.6),b-16*Math.sin(q-.6)],[a,b],[a-16*Math.cos(q+.6),b-16*Math.sin(q+.6)]],c,5)};
 if(name==='clock'){
   ring(0,6,86);line(-21,-101,21,-101,blue,10);line(0,-98,0,-81);
   for(let i=0;i<12;i++){const a=rad*i/12;line(72*Math.cos(a),6+72*Math.sin(a),62*Math.cos(a),6+62*Math.sin(a),blue,4)}
   pen([[0,-46],[0,6],[36,26]],red,7);ring(0,6,4,red,8)
 }else if(name==='target'){
   ring(-10,9,84);ring(-10,9,58,blue);ring(-10,9,31,red);ring(-10,9,8,red,15);
   pen([[58,-58],[56,-81],[81,-105],[81,-81],[106,-81],[81,-56],[58,-58]],blue,5);
   arrow(81,-81,-10,9,ink)
 }else if(name==='check'||name==='note'){
   pen([[-32,-77],[-75,-77],[-74,91],[75,91],[74,-77],[32,-77]]);
   pen([[-31,-89],[31,-89],[31,-62],[-31,-62],[-31,-89]],blue);
   for(let y=-26;y<=58;y+=39){line(-48,y,-38,y,ochre,7);line(-13,y,47,y,ink,4)}
   if(name==='check')pen([[13,9],[48,44],[110,-49]],sage,14)
 }else if(name==='pencil'){
   pen([[-92,-60],[-92,92],[48,92],[48,40]]);line(-92,-60,8,-60);
   line(-68,-25,-28,-25,blue);line(-68,7,-48,7,blue);
   pen([[-21,26],[-11,-14],[75,-99],[105,-70],[19,16],[-21,26]],ink);
   line(-11,-14,19,16);line(71,-78,7,-12,ochre,12);line(-57,56,18,54,red,9)
 }else if(name==='bulb'){
   pen(circle(0,-24,58,2.33,7.08));pen([[-40,19],[-29,38],[-25,58],[25,58],[30,38],[40,19]]);
   pen([[-9,54],[-18,-15],[0,3],[18,-15],[9,54]],ochre);line(-20,73,20,72);line(-13,87,13,86);
   for(let i=0;i<5;i++){const a=rad*i/8+Math.PI;line(78*Math.cos(a),-23+78*Math.sin(a),98*Math.cos(a),-23+98*Math.sin(a),ochre)}
 }else if(name==='sun'||name==='rain'){
   if(name==='rain'){pen([[-75,6],[-103,-4],[-106,-33],[-86,-51],[-61,-50],[-42,-82],[-12,-92],[23,-83],[42,-57],[71,-60],[94,-44],[98,-13],[79,6],[-75,6]]);
     for(let i=-63;i<=66;i+=42)line(i,33,i-13,75,blue,8)
   }else{ring(0,0,54,ochre,9);for(let i=0;i<12;i++){const a=rad*i/12;line(77*Math.cos(a),77*Math.sin(a),99*Math.cos(a),99*Math.sin(a),red,5)}}
 }else if(name==='sprout'){
   line(-84,86,84,86);pen([[0,85],[2,36],[8,0],[33,-42]],sage,8);
   pen([[5,5],[6,-39],[38,-78],[96,-91],[78,-36],[44,-6],[5,5]],sage);
   pen([[1,36],[-37,32],[-75,7],[-97,-46],[-45,-36],[-12,-15],[1,36]],sage);line(-49,-8,1,36,sage)
 }else if(name==='book'){
   for(const i of [-1,1]){pen([[0,-56],[56*i,-78],[102*i,-74],[102*i,65],[54*i,61],[0,84],[0,-56]]);
    for(let y=-32;y<45;y+=31)line(21*i,y,78*i,y-10,blue,4)}
 }else if(name==='chart'){
   pen([[-98,-90],[-98,85],[104,85]]);
   for(let i=0;i<3;i++){const x=i*56-69;pen([[x,80],[x,28-i*37],[x+34,28-i*37],[x+34,80]],blue)}
   arrow(-73,-16,71,-96,red)
 }else{
   pen(circle(0,-37,54,Math.PI,rad+.75),ink,9);pen([[40,0],[9,23],[1,39],[1,49]],ink,9);ring(1,81,6,red,14)
 }
 return paths;
}
function trace(paths,k,x,y,scale){
 ctx.save();ctx.translate(x,y);ctx.scale(scale,scale);ctx.lineCap='round';ctx.lineJoin='round';
 let left=k*paths.length;
 for(const [points,col,w] of paths){
   if(left<=0)break;
   if(points.length===0){ctx.font='bold 800px sans-serif';ctx.fillStyle=col;ctx.globalAlpha=clamp(left);ctx.fillText(w,32,838);ctx.globalAlpha=1;left--;continue}
   ctx.beginPath();ctx.moveTo(...points[0]);ctx.lineWidth=w*weight;ctx.strokeStyle=col;
   let remain=0;
   if(left<1)for(let i=1;i<points.length;i++)remain+=left*Math.hypot(points[i][0]-points[i-1][0],points[i][1]-points[i-1][1]);
   for(let i=1;i<points.length;i++){
     const [a,b]=points[i-1],[u,v]=points[i],len=Math.hypot(u-a,v-b);
     if(left<1&&remain<len){ctx.lineTo(a+(u-a)*remain/len,b+(v-b)*remain/len);break}
     ctx.lineTo(u,v);remain-=len;
   }
   ctx.stroke();left--;
 }
 ctx.restore()
}
function letter(c,color){
 if(!D.glyphs[c])return [[[],color,c]];
 const key=c+color;
 if(!cache.has(key))cache.set(key,D.glyphs[c].map((stroke,j)=>[stroke.map(([x,y])=>[x,910-y]),color,j%3===0?58:53]));
 return cache.get(key);
}
function paint(t){
 const id=D.parts.findLast(p=>p.start<=t)?.board??0,items=byBoard[id];
 const style=appearance(id);
 ink=style.ink||'#193142';blue=style.accent||D.accent;red=style.accent||'#D94B26';weight=style.stroke||1;
 ctx.fillStyle=style.bg||'#fffefa';ctx.fillRect(0,0,W,H);
 for(let y=22;y<H;y+=42)for(let x=22;x<W;x+=42){ctx.fillStyle='#e6e6df';ctx.fillRect(x,y,2,2)}
 const n=items.length;
 const text=D.title;
 if(text){
   ctx.textAlign='center';ctx.font='bold '+(vertical?49:63)+'px '+(D.fonts[style.font]||'"Songti SC","PingFang SC",serif');ctx.fillStyle=ink;
   ctx.fillText(text,vertical?494:960,vertical?362:158,vertical?800:1600);ctx.textAlign='start';
   trace([[[[-87,0],[-9,-3],[84,0]],ochre,8]],clamp((t-items[0].start)*2.8),vertical?494:960,vertical?388:192,1)
 }
 window.inkState=[];
 items.forEach((part,i)=>{
   const b=part.box,area=vertical?800:1680;
   const x=vertical?218:120+area*(b.xmin+b.xmax)/2000;
   const y=vertical?410+850*(b.ymin+b.ymax)/2000:453;
   const span=part.end-part.start, k=clamp((t-part.start)/span);
   const chars=[...part.label],mapped=chars.map(c=>letter(c,ink)),total=mapped.reduce((sum,g)=>sum+g.length,0);
   const count=clamp((k-.32)/.55)*total;
   window.inkState.push({label:part.label,ink:count,total,graphic:clamp(k/.34)});
   if(k<=0)return;
   if(i>0&&!vertical){
    const cx=x-area*.45/n;
    trace([[[[-51,0],[-6,-4],[51,0]],blue,5],[[[32,-14],[51,0],[33,15]],blue,5]],clamp(k/.08),cx,y,.88)
   }
   const iconScale=vertical ? .79:n===1?1.55:1.26;
   const ref=inserts[id+1];
   if(ref && i===0){
     const ratio=Math.min((vertical?190:area*.74/n)/ref.naturalWidth,(vertical?184:341)/ref.naturalHeight);
     const w=ref.naturalWidth*ratio,h=ref.naturalHeight*ratio;
     ctx.save();ctx.globalAlpha=ease(k/.28);ctx.drawImage(ref,x-w/2,y-h/2,w,h);ctx.restore();
   }else{
     const key=[part.icon,ink,blue,red].join(':');
     if(!cache.has(key))cache.set(key,sketch(part.icon));
     trace(cache.get(key),clamp((k-(i>0&&!vertical ? .045 : 0))/.305),x,y,iconScale);
   }
   let left=count;
   const size=vertical?Math.min(85,572/chars.length):Math.min(n===1?125:95,(area*(n === 3 ? .735 : .83)/n)/chars.length);
   const tx=vertical?337:x-size*chars.length/2,ty=vertical?y-size/2:663;
   for(const [j,g] of mapped.entries()){
     if(left>0)trace(g,clamp(left/g.length),tx+size*j,ty,size/1024);
     left-=g.length
   }
   const width=size*chars.length;
   trace([[[[0,0],[width*.2,-4],[width*.86,-2],[width+3,0]],style.line||(i===1?red:blue),6]],clamp((k-.87)/.07),tx,ty+size+15,1)
 });
}
