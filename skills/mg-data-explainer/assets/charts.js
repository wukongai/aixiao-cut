'use strict';
const decimals=()=>S.digits??2;
const fixed=x=>x.toFixed(decimals());
function dataTime(t){
 const a=S.anchors.map(([n,y])=>[t0(n),y]),last=a[a.length-1];
 if(t<=a[0][0])return a[0][1];
 if(t>=last[0])return last[1];
 const i=a.findIndex(z=>z[0]>t),[x,v]=a[i-1],[z,w]=a[i];
 const r=(t-x)/(z-x);
 // Hold each observed year. Tempo reshapes the path between fixed voice landmarks.
 
 const q=mix(v,w,r),k=Math.floor(q);
 return k+soft((q-k-.12)/.76)
}
function record(y){
 const n=S.rows.length-1;
 const i=Math.min(Math.floor(y)-S.rows[0][0],n),u=y-Math.floor(y);
 const raw=k=>{const v=S.rows[k].slice(1);return [...v,S.totals[k]]};
 const a=raw(i),b=raw(Math.min(i+1,n)),val=a.map((v,j)=>mix(v,b[j],u));
 const ids=S.labels.map((_,j)=>j),rank=arr=>ids.slice().sort((i,j)=>arr[j]-arr[i]||i-j);
 const r=rank(a),s=rank(b);
 const ranks=ids.map(j=>{
   const old=r.indexOf(j),target=s.indexOf(j);
   if(old===target)return old;
   const other=r[target],den=a[other]-a[j]+b[j]-b[other];
   const cross=den?(a[other]-a[j])/den:.5;
   return mix(old,target,soft((u-Math.max(0,Math.min(.60,cross-.2)))/.40));
 });
 return {ranks,val,ids}
}
function graphBar(x,y,w,h,c,t,hot=false){
 if(w<=.1)return;
 if(STYLE.code==='B'){
   const radius=Math.min(h*.28,w*.5);
   box(x,y-h*.26,w,h*.52,1.6,c);
   dot(x+w,y,radius+4,bg);dot(x+w,y,radius,c);dot(x+w,y,radius*.44,bg);return;
 }
 if(icons){
   const step=24,b=Math.max(1,Math.ceil(w/step));
   for(let j=0;j<b;j++){
     const dx=x+j*step,d=Math.min(21,w-j*step);
     box(dx,y-h*.43,d,h*.86,4,c);
     box(dx,y-h*.39,d,h*.12,2,rgba('#ffffff',.35))
   }
   return
 }
 const r=Math.min(w*.5,5);
 if(hot)glow(x+w,y,h*1.55,c,.18);
 box(x,y-h/2,w,h,r,grad(x,0,x+w,0,hot?shade(c,.74):rgba(c,.5),c,hot?shade(c,1.28):c));
 line(x+1,y-h/2+1,x+w-1,y-h/2+1,rgba(ice,.5),1.5);
 if(w>7)box(x+w-4,y-h/2+1,4,h-2,2,rgba(ice,.65));
 if(hot){
  const p=x+((t*.64)%1.7-.3)*w;
  box(x,y-h/2,w,h,r,grad(p-44,y-20,p+44,y+20,rgba(ice,0),rgba(ice,.18),rgba(ice,0)));
 }
}
function axis(y){
 const [a,b]=[S.rows[0][0],S.rows.at(-1)[0]],u=130,v=867,Y=1263,x=d=>mix(u,v,(d-a)/(b-a)),w=x(y);
 line(u,Y,v,Y,rgba(mist,.32),2);line(u,Y,w,Y,red,4);
 for(let i=a;i<=b;i++){
   const tick=S.ticks.includes(i),d=tick?10:5;
   line(x(i),Y-d,x(i),Y+d,i<=y?red:mist,tick?3:1.4);
   if(tick)type(i,x(i),Y+42,26,mist,550,face,'center',.25);
 }
 dot(w,Y,14,rgba(red,.22));dot(w,Y,8,red);dot(w,Y,3.5,fg);
}
function series(t,y){
 const {ranks,val:v,ids}=record(y),n=ids.length,gap=516/(n-1),a=S.rows[0][0],b=S.rows.at(-1)[0];
 const sum=v[n],pct=sum?v[0]/sum:0,change=S.cross,joined=S.combine;
 const start=joined?beat('join',at.length*.55):duration+4;
 const length=joined?Math.min(2.1,duration-start):2;
 const k=ease(t,start,.49*length);
 const combined=ease(t,start+.81*length,.17*length);
 const pair=S.ratio?active(t,beat('ratio',2),beat('question',4)+.18,.55):0;
 const bundle=joined?active(t,beat('question',4),beat('launch',5),.44):0;
 let year=Math.round(y),rank=1+Math.round(ranks[0]);
 if(y%1){
   const lo=Math.floor(y),hi=lo+1,L=record(lo).ranks[0],R=record(hi).ranks[0];
   if(L!==R)year=rank===1+L?lo:hi;
   if(change===hi)year=v[0]>=sum?hi:lo
 }
 let label=S.rankLabel||'组内排名',fact='第 '+rank+' 位',color=red;
 if(pair>.4&&v[1]){fact=(100*v[0]/v[1]).toFixed(1)+'%';label=S.labels[0]+'占'+S.labels[1]+'的比例'}
 if(bundle>.34){fact=S.question||'多少年？';color=gold;label=S.questionNote||'超过其余各项之和'}
 if(t>=start){
   color=gold;label=S.labels.slice(1).join(' ＋ ');fact=S.group;
   if(combined>.32){fact=sum?(pct*100).toFixed(1)+'%':'—';label=S.labels[0]+'占'+S.group}
   if(change&&year>=change){color=red;fact=(change-a)+' 年';label='从 '+a+' 年算起'}
   if(year===b&&y>b-.12){color=red;fact=(v[0]>=sum?'高出 ':'相差 ')+fixed(Math.abs(v[0]-sum));label=S.unit}
 }
 header(S.title,S.unit,String(year),fact,label,color,'年');
 plot(()=>{
   const orig=S.labels.some(s=>s.length>3)?355:304;
   const startX=mix(orig,121,k);
   const scale=mix((760-orig)/S.max,766/S.ceiling,k),h=mix(Math.min(68,gap*.66),58,k);
   on(1-k,()=>{for(let i=0;i<=6;i++)line(orig+i*(754-orig)/6,612,orig+i*(754-orig)/6,1245,rgba(mist,i?.17:.43),1.6,i?[3,9]:[])});
   const order=[...ids.slice(1),0];
   const row=i=>670+ranks[i]*gap;
   for(const i of order){
    const hot=i===0,shift=hot?k:ease(t,start+length*(.33+.25*(i-1)/(n-1)),length*.32);
    const x=hot?startX:mix(startX,121+v.slice(1,i).reduce((a,b)=>a+b,0)*scale,shift);
    const height=mix(row(i),hot?710:881,shift),w=v[i]*scale;
    const clash=hot?0:Math.max(...ids.filter(j=>j<i).map(j=>1-sat((Math.abs(ranks[j]-ranks[i])-.18)/.67)));
    const flash=1-ease(t,1.3,.65);
    on((1-(i>1?.76*pair:0))*(hot?1:1-.35*flash)*(1-.94*clash*(1-k)),()=>{
     if(hot){
       on(1-k,()=>box(102,height-gap*.39,804,gap*.78,11,grad(102,0,906,0,rgba(red,.17),rgba(red,.025))));
       on(flash,()=>{let q=(t*.92)%1;arc(x+w/2,height,8+44*q,0,tau,rgba(red,1-q),3.8)});
     }
     on(1-ease(t,start,.19),()=>{
       flag(i,148,height,60);
       type(S.labels[i],198,height,40,fg,hot?680:570,zh,'left',0,orig-210);
       number(fixed(v[i]),x+w+(STYLE.code==="B"?35:18),height,hot?51:46,hot?red:fg,'left',hot?720:590,Math.min(130,902-x-w-(STYLE.code==="B"?35:18)));
     });
     graphBar(x,height,Math.max(0,w-(hot?0:3*shift)),h,col[i],t,hot);
     if(hot)on(ease(t,start+.28*length,.2*length),()=>{
       flag(0,152,642,60);type(S.labels[0],201,642,44,fg,660,zh,'left',0,310);
       number(fixed(v[0]),895,642,62,red,'right',700,331)
     });
     if(i===1&&S.ratio)on(pair,()=>{
       const dx=w/S.ratio;
       for(let j=1;j<S.ratio;j++)line(x+dx*j,height-32,x+dx*j,height+32,bg,5);
       box(x,height-33,dx,66,3,gold,3);
       line(x+dx,height+40,x+dx,row(0)+40,gold,2,[6,7])
     });
    });
   }
   if(ranks[0]===n-1)on(bundle,()=>{
     path([[117,624],[107,624],[107,670+gap*(n-2)+48],[117,670+gap*(n-2)+48]],gold,3);
     for(let i=0;i<n-2;i++){let q=670+gap*(i+.5);line(139,q,159,q,gold,3);line(149,q-10,149,q+10,gold,3)}
   });
   on(1-ease(t,start+.65*length,.32*length),()=>axis(y));
   on(combined,()=>{
     for(let i=1;i<n;i++)flag(i,144+(i-1)*52,811,45);
     const sx=128+52*(n-1);
     type(S.group,sx,811,42,fg,640,zh,'left',0,597-sx);number(fixed(sum),896,811,60,gold,'right',670,274);
     trend(t,y,start+.8*length,a,b,n);
     if(y===b){
       const endAt=beat('end',at.length);
       on(active(t,endAt,duration,.32),()=>{
         box(109,768,803,164,16,rgba(gold,.08));let z=121;
         for(let j=1;j<n;j++){let w=v[j]*scale;
           on(go(t,endAt+.18*(j-1),.4),()=>{
             line(z,925,z+Math.max(0,w-4),925,col[j],3);
             if(w>55)type(S.labels[j],z+w/2,STYLE.code==='B'?840:881,27,STYLE.code==='B'?fg:contrast(col[j]),670,zh,'center',0,w-6)
           });z+=w}
       });
     }
   });
 })
}
function trend(t,y,start,a,b,n){
 const lx=196,rx=868,bot=1264,px=yy=>lx+(rx-lx)*(yy-a)/(b-a),py=v=>bot-271*v/S.ceiling;
 const yy=mix(a,y,out((t-start)/1.16)),v=record(yy).val,x=px(yy);
 for(const tick of [0,S.ceiling*.5,S.ceiling]){
   line(lx,py(tick),rx,py(tick),rgba(mist,.34),1.6,[5,6]);type(num(tick),174,py(tick),27,mist,530,face,'right',0,77)
 }
 for(const tick of S.ticks){line(px(tick),bot,px(tick),bot+11,mist,2);type(tick,px(tick),bot+42,26,mist,540,face)}
 if(yy<=a)return;
 line(x,py(S.ceiling),x,bot,rgba(fg,.28),1.5,[5,6]);
 for(const i of [n,0]){
   const c=i?gold:red,end=py(v[i]);
   const points=S.rows.filter(r=>r[0]<=yy).map(r=>[px(r[0]),py(i?S.totals[r[0]-a]:r[1])]);points.push([x,end]);
   if(!i)polygon([[lx,bot],...points,[x,bot]],grad(0,end,0,bot,rgba(c,.22),rgba(c,.03)));
   path(points,rgba(c,.13),i?11:16);path(points,c,i?5:7.5);dot(x,end,11,bg);dot(x,end,7,c)
 }
 const z=S.cross;
 if(!z)return;
 const l=record(z-1).val,r=record(z).val;
 const pos=z-1+(l[n]-l[0])/(l[n]-l[0]+r[0]-r[n]);
 if(yy<z-1||yy<pos&&S.gapLabel===undefined)return;
 const crossing=yy>=pos,when=crossing?pos:z-1,pt=record(when).val;
 const u=px(when),v0=py((pt[n]+pt[0])*.5);
 arc(u,v0,16,0,tau,fg,2.5);let p=(t*.86)%1;arc(u,v0,16+28*p,0,tau,rgba(gold,.7*(1-p)),2);
 const side=u>559?-1:1,dy=v0<1070?62:-62;
 path([[u+12*side,v0+Math.sign(dy)*12],[u+55*side,v0+dy],[u+100*side,v0+dy]],fg,2.4);
 const x0=u+side*116,limit=side<0?x0-203:890-x0;
 const msg=crossing?z+' 年反超':S.gapLabel;
 if(limit>86){box(side<0?x0-limit:x0,v0+dy-22,limit,44,8,rgba(bg,.78));type(msg,x0,v0+dy,33,fg,650,zh,side<0?'right':'left',0,limit)}
}
