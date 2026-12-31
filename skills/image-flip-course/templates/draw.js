// A hinged front sheet, with its own reverse and edge shadow. Images use contain.
root.style.background='#f5f1e7';
const styles=document.createElement('style');
styles.textContent=`
#album{position:absolute;perspective:4500px;isolation:isolate}
.page{width:100%;height:100%;position:absolute;inset:0;transform-origin:left center;transform-style:preserve-3d;background:#fffdf6;box-shadow:0 14px 48px #44280424,0 1px 3px #44280430;border-radius:3px 12px 12px 3px}
.page img{width:100%;height:100%;object-fit:contain;display:block;backface-visibility:hidden}
.page:before{content:"";position:absolute;inset:0;z-index:1;background:linear-gradient(to right,#321b0f25,transparent 4%,transparent 95%,#65351209);pointer-events:none}
.shade,.back{position:absolute;inset:0;backface-visibility:hidden}
.back{background:linear-gradient(100deg,#e8e2d4,#fffcf4 24%,#ece6d7);transform:rotateY(180deg)}
.shade{background:linear-gradient(90deg,#4b3615aa,#3a291308 87%,#fff8)}
#counter,#headline,#section{position:absolute;font-family:"Songti SC","Noto Serif CJK SC","STSong",serif;color:#243c39;font-weight:700}
#counter{font:500 36px Georgia,serif;color:var(--accent);letter-spacing:4px}
#section{font-size:34px}
#headline{font-size:91px;line-height:1.28;text-wrap:balance;overflow-wrap:anywhere}
`;document.head.append(styles);
root.style.setProperty('--accent',D.accent);
function node(id,cls,parent=root){
 const el=document.createElement('div');el.id=id;el.className=cls;parent.append(el);return el;
}
const album=node('album','measure'),num=node('counter','measure'),title=node('headline','measure'),section=node('section','measure');
function place(el,x,y,w,h){
 Object.assign(el.style,{left:x+'px',top:y+'px',width:w+'px',height:h?h+'px':'auto'})
}
const tall=D.parts.filter(p=>p.width/p.height<.96).length>D.parts.length/2;
const aw=vertical?920:tall?770:1100,ah=vertical?920*267/400:789;
const tx=vertical?165:92+aw+92,tw=vertical?750:1814-tx;
const notes=node('notes','measure'),tip=node('tip','',notes),credit=node('credit','',notes);
const ns='http://www.w3.org/2000/svg',diagram=document.createElementNS(ns,'svg');
diagram.setAttribute('viewBox','0 0 144 96');
diagram.id='diagram';root.append(diagram);
const look=document.createElement('style');
look.textContent=[
'.vertical #album{overflow:hidden;perspective:4900px;background:#e6e7e4}',
'.vertical .page{border-radius:0;box-shadow:none;background:transparent}',
'.vertical .page:before{display:none}.page img{object-position:50% 50%}',
'.vertical #headline{color:#163643;letter-spacing:3px;line-height:1.25}',
'.vertical #section{font:500 33px/1.4 "PingFang SC",sans-serif;letter-spacing:1.5px;text-align:right;color:#3b5b64}',
'.vertical #counter{text-align:right;font:italic 32px/1.25 Georgia,serif;letter-spacing:2px}',
'#notes,#diagram{position:absolute;display:none}',
'.vertical #notes{top:1082px;height:165px;display:flex;justify-content:center;flex-direction:column}',
'#diagram{width:138px;height:98px;top:1115px;left:163px;stroke:#216a77;stroke-linecap:round;stroke-linejoin:round;fill:none}',
'#tip{font-size:46px;line-height:1.33;letter-spacing:1px;color:#183e49;margin:0 0 10px;font-weight:600;overflow-wrap:anywhere}',
'#credit{font-size:25px;line-height:1.32;font-weight:500;color:#45636b;overflow-wrap:anywhere}',
'#credit b{font:italic 29px/1.25 Georgia,serif;color:#186373}',
'main.vertical #caption{font-size:49px;font-weight:500;line-height:1.34;text-align:center;color:#203941;bottom:auto;top:1335px;left:164px;width:752px;display:grid;align-items:center;min-height:134px;text-wrap:balance}'
].join('\n');document.head.append(look);
if(vertical){
 album.className='photo';
 place(album,(W-aw)/2,299,aw,ah);
 place(title,162,966,362);place(section,520,980,398);place(num,524,1039,394);
}else{
 notes.className='';
 place(album,92,80,aw,ah);place(num,tx,203,tw);place(section,tx,285,tw);place(title,tx,393,tw);
}
section.textContent=D.title;
function fit(el,size,limit){
 el.style.fontSize=size+'px';
 while((el.scrollWidth>el.clientWidth+1||el.offsetHeight>limit)&&size>21)el.style.fontSize=(size-=1)+'px';
}
function explain(p,style){
 const paths=p.diagram||[],has=paths.length>0;
 diagram.replaceChildren();
 diagram.style.display=has?'block':'none';
 diagram.setAttribute('stroke-width',String(3.8*(style.stroke||1)));
 for(const item of paths){
    const path=document.createElementNS(ns,'path');
    for(const [k,v] of Object.entries(item))path.setAttribute(k,v);
    diagram.append(path);
 }
 notes.style.borderLeft=has?'2px solid #b2c6c6':'';
 notes.style.paddingLeft=has?'29px':'';
 place(notes,has?330:163,1082,has?587:754,165);
 tip.textContent=p.hint||'';
 tip.style.color=style.ink||'';
 credit.replaceChildren();
 const en=document.createElement('b');en.textContent=p.nameEn||'';
 credit.append(en,document.createTextNode((p.credit&&p.nameEn?'  /  ':'')+(p.credit||'')));
 fit(tip,46,p.credit||p.nameEn?103:147);
 fit(credit,25,43);
 notes.style.opacity=title.style.opacity;
}
const pages=D.parts.map((p,i)=>{
 const el=node('','page',album);el.style.zIndex=String(2000-i);
 const im=new Image();im.src=p.src;el.append(im);
 const sh=node('','shade',el);node('','back',el);
 return {el,sh};
});
function paint(t){
 const idx=Math.max(0,D.parts.findLastIndex(p=>p.start<=t));
 const p=D.parts[idx];num.textContent=String(idx+1).padStart(2,'0')+'  /  '+String(pages.length).padStart(2,'0');
 title.textContent=p.label;
 const style=appearance(idx);
 for(const el of [section,title,notes])el.style.fontFamily=D.fonts[style.font]||'';
 title.style.color=section.style.color=style.ink||'';
 root.style.background=style.bg||(vertical?'#f3f2ed':'#f5f1e7');
 fit(section,vertical?33:34,vertical?56:90);
 fit(title,vertical?83:88,vertical?111:402);
 title.style.opacity=idx===0?1:clamp(.12+(t-p.start)*4);
 const by=vertical?1287:823;
 if(vertical){
   explain(p,style);
   ctx.lineCap='round';ctx.strokeStyle='#CBD1CB';ctx.lineWidth=3;
   ctx.beginPath();ctx.moveTo(tx,by);ctx.lineTo(tx+tw,by);ctx.stroke();
 }
 ctx.strokeStyle=style.line||style.accent||D.accent;ctx.lineWidth=(vertical?4:5)*(style.stroke||1);
 ctx.beginPath();ctx.moveTo(tx,by);
 ctx.lineTo(tx+tw*(idx+clamp((t-p.start)/(p.end-p.start)))/pages.length,by);ctx.stroke();
 pages.forEach(({el,sh},i)=>{
   const point=D.parts[i],len=Math.min(.67,(point.end-point.start)*.42);
   const turn=i===pages.length-1?0:ease((t-point.end+len)/len);
   el.style.visibility=(i<idx||i>idx+1)?'hidden':'visible';
   el.style.transform='translateZ('+(-aw*.77*Math.sin(turn*Math.PI))+'px) rotateY('+(-turn*176)+'deg)';
   sh.style.opacity=String((i===idx+1?1-ease((t-p.end+Math.min(.67,(p.end-p.start)*.42))/Math.min(.67,(p.end-p.start)*.42)):Math.sin(turn*Math.PI))*.8);
 });
}
