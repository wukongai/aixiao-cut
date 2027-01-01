// This file handles the clock, measured captions, source images, ink and checking.
// The host supplies draw(frame). No motion instructions are parsed from the input JSON.
async function setup({doc, photos, glyphs, fonts}) {
  const {plan:{cuts,lines,scenes}, framesize:[W,H], fps, palettes}=doc;
  const img=await Promise.all(photos.map(async src=>{let p=new Image();p.src=src;await p.decode();return p}));
  const canvas=document.querySelector('canvas');canvas.width=W;canvas.height=H;
  const g=canvas.getContext('2d',{alpha:false});
  const safe=[W*.06,H*.15,W*.85,H*.78], cache=new Map();
  const stats=scenes.map(()=>({frames:0,artFrames:0,strokes:0,written:{},letters:0,images:[],texts:0,labels:0}));
  const allowed=scenes.map(a=>a.write||"").join("");
  const typecard=doc.skill==="text-motion-card";
  const table=doc.scene_type==="chart"?structuredClone(doc.plan.data):null;
  let min=0,max=0,captioning=false,bound=false,frame=0;
  const runs=scenes.map(()=>new Map());
  if(table){
    for(const row of table.rows){
      for(const n of row.slice(1)){min=Math.min(n,min);max=Math.max(n,max)}
      Object.freeze(row)
    }
    Object.freeze(table.rows);Object.freeze(table.series);Object.freeze(table);
  }
  function point(r,c){
    if(!table||!Number.isInteger(r)||!Number.isInteger(c)||!table.rows[r]||!table.series[c])
      throw Error("数据索引越界");
    const [label,...values]=table.rows[r],value=values[c], span=max-min||1;
    return {label,name:table.series[c],value,unit:table.unit,min,max,level:(value-min)/span,zero:-min/span}
  }
  // Bind the actual number and unit. The author owns geometry, grouping, timing and meaning.
  function fact(r,c,x,y){
    const {value,unit}=point(r,c),s=String(value)+unit;
    const m=g.measureText(s),z=g.getTransform();
    const area=Math.abs(z.a*z.d-z.b*z.c);
    const w=m.width*area/(Math.hypot(z.c,z.d)||1);
    const h=(m.actualBoundingBoxAscent+m.actualBoundingBoxDescent)*area/(Math.hypot(z.a,z.b)||1);
    bound=true;
    try{g.fillText(s,x,y)}finally{bound=false}
    if(!Number.isFinite(h+w)||h<26||w<10*Array.from(s).length||typeof g.fillStyle!=="string")return;
    const ink=g.fillStyle,alpha=ink.startsWith("rgba(")?parseFloat(ink.split(",").at(-1)):
      ink.includes("/")?parseFloat(ink.split("/").at(-1)):1;
    if(!Number.isFinite(alpha)||g.globalAlpha*alpha<.65)return;
    const key=r+"/"+c,map=runs[stats.indexOf(stat)],last=map.get(key);
    if(last?.i===frame)return;
    const n=last?.i===frame-1?last.n+1:1;
    map.set(key,{i:frame,n});
    stat.facts??={};stat.facts[key]=Math.max(n,stat.facts[key]||0)
  }
  let shown="",printed="";
  const exposures=scenes.map(()=>new Map());
  const letters=s=>Array.from(String(s).normalize('NFC').replace(/[^\p{L}\p{N}]/gu,''));
  let stat, now, edge=[W,H,W,H];
  function bounds(l,t,r,b,s){
    if(![l,t,r,b].every(Number.isFinite)||l<safe[0]||t<safe[1]||r>safe[2]||b>safe[3])
      throw Error("文字越界 "+now+"s "+s+" "+[l,t,r,b].map(Math.round).join(","));
    edge=[Math.min(edge[0],l),Math.min(edge[1],t),Math.min(edge[2],W-r),Math.min(edge[3],H-b)]
  }
  const fill=g.fillText.bind(g),stroke=g.strokeText.bind(g);
  for(const [k,draw] of [['fillText',fill],['strokeText',stroke]])g[k]=(s,x,y,...rest)=>{
    if(table&&!bound&&!captioning&&/\p{N}/u.test(s)&&
       !table.rows.some(row=>row[0]===s)&&!table.series.includes(s)&&s!==table.source&&s!==table.unit)
      throw Error("数值请用 fact 绑定原表，行名和序列名请原样使用");
    const m=g.measureText(s), z=g.getTransform(), box=[];
    for(let a of [x-m.actualBoundingBoxLeft,x+m.actualBoundingBoxRight])
      for(let b of [y-m.actualBoundingBoxAscent,y+m.actualBoundingBoxDescent])box.push(z.transformPoint({x:a,y:b}));
    bounds(Math.min(...box.map(p=>p.x)),Math.min(...box.map(p=>p.y)),Math.max(...box.map(p=>p.x)),Math.max(...box.map(p=>p.y)),s);
    if(typecard){
      // Check even small translucent marks. Readability also needs real screen size.
      printed+=s;
      const height=(m.actualBoundingBoxAscent+m.actualBoundingBoxDescent)*Math.hypot(z.c,z.d);
      const width=Math.min(m.width,rest[0]??Infinity)*Math.hypot(z.a,z.b);
      const paint=k==='fillText'?g.fillStyle:g.strokeStyle;
      const alpha=typeof paint==='string' && paint.startsWith("rgba(")?parseFloat(paint.split(",").at(-1)):1;
      if(g.globalAlpha*alpha>=.65 && height>=28 && width>=letters(s).length*10)shown+=s
    }
    stat.texts++;draw(s,x,y,...rest)
  }
  const small=document.createElement('canvas');small.width=72;small.height=96;
  const sample=small.getContext('2d',{willReadFrequently:true});
  let firstArt=null,artChanged=false;
  function inspectArt(){
    // Sample before the shared subtitles so empty frames with moving captions cannot pass.
    sample.drawImage(canvas,0,0,72,96);
    const m=sample.getImageData(0,0,72,96).data;
    let detail=0,change=0;
    if(!firstArt)firstArt=m;
    for(let i=0;i<m.length;i+=4){
      if(Math.abs(m[i]-m[0])+Math.abs(m[i+1]-m[1])+Math.abs(m[i+2]-m[2])>20)detail++;
      if(Math.abs(m[i]-firstArt[i])+Math.abs(m[i+1]-firstArt[i+1])+Math.abs(m[i+2]-firstArt[i+2])>20)change++;
    }
    if(detail>8)stat.artFrames++;
    if(change>8)artChanged=true;
  }
  const drawImage=g.drawImage.bind(g);
  g.drawImage=(photo,...args)=>{const i=img.indexOf(photo);if(i>=0&&!stat.images.includes(i))stat.images.push(i);drawImage(photo,...args)}
  const blend=v=>Math.max(0,Math.min(1,v));
  function write(text,x,y,size,progress,color,weight=1){
    if(progress<=0)return;
    const chars=Array.from(text),total=chars.reduce((a,c)=>a+glyphs[c].length,0);
    let left=total*blend(progress);
    g.save();g.strokeStyle=color;g.lineJoin=g.lineCap='round';
    for(let [k,c] of chars.entries()){
      if(left<=0)break;
      if(!allowed.includes(c))throw Error('本稿缺少书写词 '+c)
      stat.written[c]=true;
      let ox=x+(k-chars.length/2)*size,oy=y-size/2;
      const z=g.getTransform(),box=[];
      for(let x of [ox,ox+size])for(let y of [oy,oy+size])box.push(z.transformPoint({x,y}));
      bounds(Math.min(...box.map(p=>p.x)),Math.min(...box.map(p=>p.y)),
             Math.max(...box.map(p=>p.x)),Math.max(...box.map(p=>p.y)),c);
      stat.letters++;
      for(const points of glyphs[c]){
        if(left<=0)break;
        let len=blend(left--)*(points.length-1);
        g.beginPath();g.lineWidth=size*.057*weight;
        for(let j=0;j<=Math.ceil(len);j++){
          const [a,b]=points[j], [u,v]=points[Math.max(j-1,0)], q=blend(j-len);
          g.lineTo(ox+size*(a+(u-a)*q)/1024,oy+size*(910-b-(v-b)*q)/1024)
        }
        g.stroke();stat.strokes++;
      }
    }
    g.restore()
  }
  function caption(s,pal){
    s=s.replace(/[，。]$/u,'');
    const font=fonts[pal.font]||(pal.font && /^[\w\u3400-\u9fff -]+$/.test(pal.font) ? '"'+pal.font+'",' : '')+'"PingFang SC","Noto Sans CJK SC",sans-serif';
    let size=Math.round(W<H?52:48);
    const max=W*.75;
    do { g.font='600 '+size+'px '+font; if(g.measureText(s).width<=max)break;size-- }while(size>=40);
    if(size<40)throw Error('请在语义停顿处继续分句 '+s)
    g.textAlign='center';g.textBaseline='middle';g.fillStyle=pal.sub||pal.ink;
    g.fillText(s,W*.455,H*(W<H?.742:.729));stat.labels++
  }
  await document.fonts.ready;
  window.snap=i=>{
    const t=i/fps;now=t;
    const floor=Math.min(lines.length-1,cuts.findLastIndex(a=>a<=t));
    const f=floor+blend((t-cuts[floor])/(cuts[floor+1]-cuts[floor]));
    const scene=scenes.findLastIndex(s=>floor>=s.start), item=scenes[scene];
    const start=cuts[item.start],end=cuts[scenes[scene+1]?.start??lines.length],P=palettes[scene];
    stat=stats[scene];stat.frames++;shown='';printed='';
    g.save();g.fillStyle=P.bg;g.fillRect(0,0,W,H);
    g.lineCap=g.lineJoin='round';
    const span=end-start, local=t-start, v=blend(local/span), motion=v**(1/(P.speed||1))
    frame=i;
    window.draw({table,point,fact,g,t,i,f,floor,scene,start,end,elapsed:local,progress:v,motion,
                 item,lines,cuts,W,H,img,P,write,cache,fonts,safe});
    g.restore();
    if(stat.frames===1||i%6===0||!stat.artFrames)inspectArt();
    if(typecard){
      const seen=letters(shown);
      const read=exposures[scene];
      if(letters(printed).some(c=>/\p{Script=Han}/u.test(c)&&!lines[floor].includes(c)))
        throw Error("画面出现本页原文以外的汉字");
      if(/watermark|preview|sample|demo|test|水印|样片/i.test(printed.replace(/\s/g,"")) && !lines[floor].includes(printed))
        throw Error("请检查画面是否含测试字样");
      // Count continuous readable frames per glyph occurrence, allowing sequential lines.
      const holds=letters(lines[floor]).map((c,n)=>{
        const ix=seen.indexOf(c),[run,old]=read.get(n)||[0,0];
        const next=ix<0?0:run+1;
        if(ix>=0)seen.splice(ix,1);
        const best=Math.max(old,next);
        read.set(n,[next,best]);
        return best
      });
      stat.hold=Math.min(...holds)
    } else {g.save();captioning=true;caption(lines[floor],P);captioning=false;g.restore()}
    return canvas.toDataURL('image/jpeg',.96).split(',')[1]
  };
  window.audit=()=>({edge,stats,artChanged})
}
