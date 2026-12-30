// The host owns the story. This renderer executes a bounded tree of graphic primitives.
const book=ART.design, grainMap=grain(914,1543,8392), paperGrain=layer(()=>{
 for(let j=0;j<6000;j++){
  let x=rnd(j+7)*W,y=rnd(j*23)*H
  L(x,y,x+6*sin(j),y+14*cos(j*9),j%3?'#7840240f':'#ffffff52',.6+1.5*rnd(j))
 }
 texture(grainMap,'overlay',.065)
})
const brushCache=new Map()
function changeInk(tone){R=tone}
function sample(v,u,def=0){
 if(v===undefined)return def
 if(!Array.isArray(v))return v
 if(Array.isArray(v[0]))return easedSpline(u,v)
 let f=u*(v.length-1),i=min(v.length-2,floor(f))
 return mix(v[i],v[i+1],sc(f-i))
}
function color(name){
 const ink=S==='water'
 return ({accent:R,ink:ink?'#1b393b':B,black:K,white:'#fffdf5',paper:ink?'#f7efdd':I,
         shade:ink?'#809a90':grey,none:null})[name]??(name==='none'?null:name)
}
function paintColor(value,y,h){
 return Array.isArray(value)?grad(0,y,0,y+h,...value.map(color)):color(value)
}
function drawing(d){
 if(!brushCache.has(d)){
  const node=document.createElementNS('http://www.w3.org/2000/svg','path')
  node.setAttribute('d',d)
  const len=node.getTotalLength()
  if(!len)throw Error('空矢量轮廓')
  brushCache.set(d,{node,len,box:node.getBBox(),shape:new Path2D(d)})
 }
 return brushCache.get(d)
}
function pigmentMark(item,u,seed){
 const {node,len,box,shape}=drawing(item.d)
 const value=paintColor(item.fill||'ink',box.y,box.height||120), edge=color(item.stroke)
 const penSize=sample(item.pen,u,3)
 if(item.type==='wash'){
  // Uneven capillary edges and dispersed ink on the paper.
  for(let i=0;i<9;i++){
   let r=(i+1)*1.55
   put(r*cos(i*3.42),r*sin(i*3.42));fade(.088);ink(value,null,0,shape);end()
  }
  put();fade(.81);ink(value,edge,penSize,shape);end()
  if(value){
   put();fade(.24)
   for(let j=0;j<min(275,len*.19);j++){
    const p=node.getPointAtLength(len*rnd(j+seed*23)),d=3+15*rnd(81+j)**3
    ellipse(p.x,p.y,d*.54,d*.94,rnd(j*3)*PI,value)
   }
   end()
  }
 }else{
  if(value)ink(value,null,0,shape)
  if(item.type==='hatch')screen(item.d)
  if(item.draw!==undefined){
   const progress=sample(item.draw,u)
   if(progress===0)return
   c.setLineDash([len*progress,len+5])
  }
  if(edge)ink(null,edge,penSize,shape)
 }
}
function hand(side,angle,time){
 // Pivot the forearm about the elbow. The fingers move with the wrist.
 put(174*side,222,.1*side,side,1)
 path('M-38 -37 Q22 -68 64 10 L186 212 L81 276 L-40 83Z',P,K,8)
 put(135,229,(side*angle-8)*PI/180)
 path('M-55 10Q-49 73 2 63Q68 57 61 -7L51 -226L-55 -226Z',I,B,8)
 path('M-52 -186 L-62 -233 L43 -238 L53 -191Z',I,K,7)
 for(let i=0;i<8;i++)L(-46+i*12,-226,-38+i*12,-193,B,2.6)
 put(-8,-235,.08+.05*cos(time*4))
 path('M-36 3 Q-67 -19 -89 -74Q-91 -88 -79 -90Q-66 -92 -47 -66 L-57 -131Q-57 -154 -42 -147L-20 -93L-29 -163Q-28 -181 -10 -174L6 -98 L8 -158Q20 -175 30 -150 L28 -89 L45 -127 Q63 -141 65 -116 L49 -37 Q41 -5 24 5Z',I,K,7)
 line('M-44 -63 Q-8 -60 -6 -31 M-25 -70 L19 -61',B,3.4)
 end();end();end()
}
function actress(item,u,t){
 const fright=sample(item.fear,u),smile=sample(item.smile,u),turn=sample(item.tilt,u)
 const breath=4*sin(3.46*t)
 put(0,105+breath)
 const coat='M-132 28 Q-162 33 -206 77Q-239 96 -278 270 L-297 533L293 510 L246 118 Q212 63 151 46 L115 -61 L-98 -62Z'
 path(coat,'#dbd8ca',B,8)
 const mid='M-136 -35 Q-113 12 19 19 Q113 7 128 -28L150 84Q37 173 -170 75Z'
 path(mid,I,B,7)
 for(let i=-6;i<7;i++){let x=i*20;L(x,30-.0019*x*x,x+4,102-.0018*x*x,B,3)}
 path('M-130 101L-213 163 L-160 222 L-203 272L-142 514H156L167 228L217 174L125 96Q41 164 -130 101Z',I,B,6)
 for(let j=0;j<6;j++){
  let y=179+j*56
  line('M-173 '+y+' Q-41 '+(y+63)+' 160 '+(y+7),B,23)
 }
 end()
 put(0,621+breath)
 path('M-260 -18L263 -34L232 425L53 431 L0 80L-49 431L-231 417Z','#25272c',B,8)
 for(let side of [-1,1]){
  put(150*side,407,0,side,1)
  path('M-87 -11H80L180 47Q187 93 114 90H-76Z',I,B,8)
  L(-68,65,168,65,K,7);L(37,4,92,44,B,4);end()
 }
 end()
 gaze=sample(item.look,u)
 face(0,breath+sample(item.nod,u),turn*PI/180+.022*sin(t*2.75),t,fright,smile)
 gaze=null
 hand(-1,sample(item.left,u,-35),t)
 hand(1,sample(item.right,u,35),t)
}
function place(items,u,t){
 for(const [seed,item] of items.entries()){
  let a=sample(item.opacity,u,1)
  if(a<.001)continue
  put(sample(item.x,u),sample(item.y,u),sample(item.turn,u)*PI/180,sample(item.scale,u,1))
  fade(a)
  const w=sample(item.w,u),h=sample(item.h,u),pw=sample(item.pen,u,3)
  let col=paintColor(item.fill||'ink',-h/2,h||1),stroke=color(item.stroke)
  switch(item.type){
   case 'group':
    if(item.clip)c.clip(drawing(item.clip).shape)
    place(item.layers,u,t);break
   case 'use':place(book.symbols[item.name],u,t);break
   case 'oval':ellipse(0,0,w*.5,h*.5,0,col,stroke,pw);break
   case 'rect':rect(-w/2,-h/2,w,h,col,stroke,pw,sample(item.radius,u));break
   case 'path':case 'wash':case 'hatch':pigmentMark(item,u,seed+1);break
   case 'girl':actress(item,u,t);break
   case 'glow':case 'mist':{
    let r=sample(item.r,u,100)
    put(0,0,0,w?w/2:r,h?h/2:r)
    const g=c.createRadialGradient(0,0,0,0,0,1)
    g.addColorStop(0,col||I);g.addColorStop(1,(col||I).slice(0,7)+'00')
    dot(0,0,1,g);end();break
   }
   case 'rain':{
    let drift=sample(item.wind,u,-78)
    for(let j=0;j<(item.count||120);j++){
     const z=.38+.62*rnd(j*83),age=fract(rnd(j+20)+t*.79*z)
     const x=fract(rnd(j*37+1)+age*drift/W)*W,y=age*(H+98)-49
     L(x,y,x+.016*drift,y+46*z,stroke||'#ffffffbf',z*pw)
    }
    break
   }
   case 'ripple':
    for(let j=0;j<4;j++){
     let v=fract(.25*j+u)
     put();fade(bump(v));ellipse(0,0,w*v*.5,h*v*.5,0,null,stroke||I,pw);end()
    }
  }
  end()
 }
}
let cacheKey='', plate
function scene(elapsed){
 const idx=min(3,floor(elapsed)),u=elapsed-idx, frame=book.frames[idx]
 const key=idx+':'+style.accent
 if(cacheKey!==key){
  plate=layer(()=>{
   fill(color('paper'))
   fill(paintColor(frame.background||'paper',0,H)||color('paper'))
   if(imgs[idx]){
    const img=imgs[idx],r=max(W/img.naturalWidth,H/img.naturalHeight)
    c.drawImage(img,(W-r*img.naturalWidth)/2,(H-r*img.naturalHeight)/2,img.naturalWidth*r,img.naturalHeight*r)
   }
   place(frame.back||[],0,0)
  })
  cacheKey=key
 }
 paste(plate)
 place(frame.layers,u,u*(config.cuts[idx+1]-config.cuts[idx]))
 if(S==='water')paste(paperGrain,0,0,.94)
 texture(grainMap,'overlay',S==='water'?.145:.14)
}
