// The web preview and frame exporter seek this same deterministic timeline.
(() => {
'use strict';
const d=window.lessonData, $=id=>document.getElementById(id);
const frame=$('frame'),scene=$('scene'),portrait=d.aspect==='9:16', films={};
const clamp=x=>Math.min(1,Math.max(0,x)), ease=x=>1-(1-clamp(x))**3;
const ruler=document.createElement('canvas').getContext('2d');
const make=(parent,cls,text,tag='div')=>{
  const el=document.createElement(tag);
  el.className=cls;
  if(text)el.textContent=text;
  parent.append(el);
  return el;
};
function fit(el,width,min=26,balance=false){
  if(!el.textContent)return;
  const cs=getComputedStyle(el),original=parseFloat(cs.fontSize);
  ruler.font=[cs.fontWeight,cs.fontSize,cs.fontFamily].join(' ');
  ruler.letterSpacing=cs.letterSpacing==='normal'?'0px':cs.letterSpacing;
  const m=ruler.measureText(el.textContent);
  const k=Math.min(1,width/Math.max(1,m.width));
  if(k<1)el.style.fontSize=Math.max(min,Math.floor(original*k))+'px';
  if(balance)el.style.translate=(Math.round((m.width+m.actualBoundingBoxLeft-m.actualBoundingBoxRight)*k*2)/4)+'px 0';
}
function slide(el,p,h=27){
  el.style.opacity=p;
  el.style.transform='translateY('+((1-p)*h)+'px)';
}
frame.dataset.aspect=d.aspect;
frame.className=portrait?'portrait':'';
$('course').textContent=d.title;
$('chapter').textContent=d.chapter;
const marks=d.track,span=d.track_duration,room=1728-10*(marks.length-1);
const parts=marks.map((a,j)=>{
  const start=a.at,end=marks[j+1]?.at??span;
  const x=Math.round(start*room/span), width=Math.round(end*room/span)-x;
  const part=make($('track'),'trackPart');
  part.style.width=width+'px';
  const fill=make(part,'','', 'i'),label=make(part,'',a.label,'span');
  fit(label,width+4,17);
  return {start,end,x:x+10*j,width,part,fill};
});
const pin=make($('track'),d.avatar?'marker person':'marker');
let head,glint;
if(d.avatar){
  head=make(pin,'','','img');head.src=d.avatar;glint=make(pin,'','','i');
}
function track(t){
  const active=Math.max(0,parts.findLastIndex(s=>s.start<=t));
  const k=parts[active],pos=clamp((t-k.start)/Math.max(.001,k.end-k.start-1/d.fps));
  parts.forEach((a,j)=>{
    a.fill.style.transform='scaleX('+(j<active?1:j===active?pos:0)+')';
    a.part.classList.toggle('active',j===active);
  });
  const bell=x=>x>0&&x<1?Math.sin(x*Math.PI)**2:0;
  let f=t*30,h=3.3*bell(f/18),rot=4.1*bell(f/22),shine=bell(f/23),dx=0;
  if(active>0&&(t-k.start)*30<28||active<parts.length-1&&(k.end-t)*30<10){
    f=(t-(active>0&&(t-k.start)*30<28?k.start:k.end))*30;
    const q=clamp((f+9.5)/18);
    dx=10*(q*q*(3-2*q)-(f>=0?1:0));
    h=5.7*bell((f+10)/21)-1.55*bell((f-11)/10);
    rot=-5.5*bell((f+9)/17)+2.9*bell((f-8)/14);
    shine=bell((f+5)/25);
  }
  pin.style.transform='translateX('+(k.x+k.width*pos+dx)+'px)';
  if(head){
    head.style.transform='translateY('+(-h)+'px) rotate('+rot+'deg)';
    glint.style.opacity=Math.min(1,shine*2);
    glint.style.transform='translateY('+(-3*shine)+'px) scale('+shine+')';
  }
}
function cardDeck(parent,page,style){
  const deck=make(parent,'deck');
  const tiles=page.items.map((item,j)=>{
    const tile=make(deck,'tile');
    make(tile,'serial',String(j+1).padStart(2,'0'),'span');
    const symbol=make(tile,'symbol');
    symbol.innerHTML=icon(Object.hasOwn(glyphs,item.icon)?item.icon:'book');
    symbol.style.transformOrigin='left';
    const label=make(tile,'',item.title,'b'),detail=make(tile,'',item.detail,'small');
    let stroke;
    if(style==='B'){
      tile.insertAdjacentHTML('beforeend','<svg class="pen-stroke" viewBox="0 0 540 325" preserveAspectRatio="none" fill="none"><path d="M16 8 Q234 -3 530 6 L536 318 Q271 311 7 320 L4 10 L90 4" pathLength="1" stroke="currentColor" stroke-width="4.5" stroke-dasharray="1" stroke-linecap="round"/></svg>');
      stroke=tile.lastChild;
    }
    return {tile,symbol,label,detail,stroke};
  });
  tiles.forEach(({tile,label,detail})=>{
    const cs=getComputedStyle(tile),w=tile.clientWidth-parseFloat(cs.paddingLeft)-parseFloat(cs.paddingRight);
    fit(label,w,24);fit(detail,w,20);
  });
  return (t,s)=>{
    const idx=page.items.findLastIndex(item=>t+.001>=item.at);
    tiles.forEach(({tile,symbol,label,detail,stroke},j)=>{
      const age=t-page.items[j].at, p=ease(age/.31);
      tile.className='tile '+(j===idx?'now':j<idx?'past':'future');
      tile.style.opacity=.29+.71*ease((s-.065*j)/.4);
      symbol.style.opacity=.4+.6*p;
      symbol.style.transform='translateY('+(65*(1-p))+'px) scale('+(1.26-.26*p)+')';
      slide(label,p,16);slide(detail,ease((age-.12)/.39),16);
      if(stroke){
        stroke.style.color=j===idx?'var(--edge)':'#b7c2cf';
        stroke.style.strokeDashoffset=1-ease((s-.06*j)/.54);
      }
    });
  };
}
function mount(p,n){
  const edit=d.edits[n+1]||{},style=edit.style||d.style;
  scene.replaceChildren();
  frame.dataset.style=style;
  frame.style.fontFamily=d.fonts?.[edit.font]||'';
  frame.style.setProperty('--weight',String(edit.stroke||1));
  $('course').style.fontSize=$('chapter').style.fontSize='';
  const palette={...edit};
  if(edit.accent && !edit.line)palette.line=palette['hero-line']=edit.accent;
  if(edit.line)palette['hero-line']=edit.line;
  if(edit.accent)palette.progress=palette.active=edit.accent;
  for(const key of ['ink','bg','line','accent','sub','edge','hero-line','active','progress']){
    frame.style.setProperty('--'+key,palette[key]||'');
  }
  const img=edit.image||p.image, illustration=p.kind==='illustration'&&portrait&&!img;
  frame.dataset.illustration=illustration?'yes':'no';
  if(illustration){
    films[style]??=portraitFilm(d,style);
    return t=>{
      const cv=films[style](t,p.art,edit);
      if(scene.firstChild!==cv)scene.replaceChildren(cv);
    };
  }
  const cover=p.kind==='cover', cards=p.kind==='cards';
  const box=make(scene,'center '+(img?'split ':'')+(cover?'cover':cards?'cards':'idea'));
  const column=img?make(box,'head'):box;
  const title=edit.title||p.title;
  const leadText=edit.lead??p.lead;
  const lead=leadText?make(column,'lead',leadText):null;
  const headline=make(column,cards?'topic':cover?'hero':'focus');
  const hit=edit.accentText??p.accent;
  let rule;
  if(!cards&&hit&&title.includes(hit)){
    const pos=title.indexOf(hit);
    headline.append(title.slice(0,pos));
    const mark=make(headline,'',hit,'em');
    rule=make(mark,'rule','','i');
    headline.append(title.slice(pos+hit.length));
  }else headline.textContent=title;
  if(cover&&lead)column.append(lead);
  const figure=img?make(box,'figure'):null;
  if(img)make(figure,'','','img').src=img;
  const width=column.clientWidth-3;
  fit(headline,width,32,!img);
  if(lead)fit(lead,width,24,!img);
  const deck=cards?cardDeck(column,p,style):null;
  return (t,s)=>{
    slide(headline,cover?ease((s+.25)/.46):cards?ease((s+.075)/.4):ease((s+.19)/.41));
    if(rule)rule.style.transform='scaleX('+ease((s-(cover?.76:1))/.36)+')';
    if(lead)slide(lead,cover?ease((s-.12)/.44):ease((s+.16)/.38));
    if(deck)deck(t,s);
    if(img)figure.firstChild.style.transform='scale('+(.935+.065*ease(s/.85))+')';
  };
}
let last=-1,render,cueText=null,time=0;
function draw(t){
  time=Math.min(d.duration-.000001,Math.max(0,t));
  const f=Math.floor(time*d.fps+1e-6);
  const n=Math.max(0,d.pages.findLastIndex(p=>p.frame<=f)),p=d.pages[n];
  if(last!==n){
    last=n;cueText=null;render=mount(p,n);
    fit($('course'),portrait?425:900,23);
    fit($('chapter'),portrait?292:710,22);
  }
  render(time,time-p.frame/d.fps);
  const cue=d.cues.findLast(c=>c.start<=time+.00051);
  const text=cue&&time<cue.end?cue.text:'';
  if(cueText!==text){
    cueText=text;
    const el=$('caption');
    el.style.fontSize='';
    el.textContent=text.replace(/\n/g,'');
    fit(el,portrait?1524:1668,26);
    if(portrait)while(el.offsetHeight>152&&parseFloat(getComputedStyle(el).fontSize)>26)
      el.style.fontSize=(parseFloat(getComputedStyle(el).fontSize)-1)+'px';
  }
  if(!portrait)track(time);
  return n;
}
window.draw=draw;
window.ready=async()=>{
  await Promise.all([...document.images].map(im=>im.decode()));
  await document.fonts.ready;
};
window.checkLayout=()=>{
  const bad=[];
  const [left,top,right,bottom]=portrait?[64,288,918,1498]:[35,16,1885,1064];
  const bb=frame.getBoundingClientRect(),k=bb.width/frame.offsetWidth;
  for(const el of frame.querySelectorAll('.hero,.lead,.focus,.topic,.tile b,.tile small,.topline,.cap span,.figure,.trackPart span')){
    if(!el.offsetWidth)continue;
    const b=el.getBoundingClientRect(),parent=el.closest('.tile')?.getBoundingClientRect();
    if((b.left-bb.left)/k<left||(b.top-bb.top)/k<top||(b.right-bb.left)/k>right||(b.bottom-bb.top)/k>bottom||
      (parent&&(b.left<parent.left||b.right>parent.right))||el.scrollWidth>el.clientWidth+3)
      bad.push((el.className||el.tagName)+' '+el.textContent.slice(0,24));
  }
  return bad;
};
function resize(){
  frame.style.transform='scale('+Math.min(innerWidth/frame.offsetWidth,innerHeight/frame.offsetHeight)+')';
}
resize();addEventListener('resize',resize);draw(0);
window.__timelines={lesson:{seek(t){draw(t);return this},totalTime(t){return t===undefined?time:this.seek(t)},time(t){return this.totalTime(t)},totalDuration(){return d.duration},duration(){return d.duration},timeScale(){return this},pause(){return this},play(){return this}}};
const audio=d.audio?new Audio(d.audio):null;
let playing=false,start=0;
function tick(){
  if(!playing)return;
  draw(audio?audio.currentTime:(performance.now()-start)/1000);
  if(audio?audio.ended:time>=d.duration-.00001)playing=false;
  else requestAnimationFrame(tick);
}
frame.onclick=async()=>{
  if(playing){audio?.pause();playing=false;return}
  if(time>=d.duration-.02)draw(0);
  if(audio){audio.currentTime=time;await audio.play()}
  start=performance.now()-1000*time;playing=true;tick();
};
})();
