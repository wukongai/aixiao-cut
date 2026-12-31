'use strict';
function circleBadge(x,y,r,label,c){
 dot(x,y+5,r,shade(c,.64));dot(x,y,r,c);
 arc(x,y,r-6,-PI*.85,-PI*.32,rgba('#ffffff',.46),2);
 type(label,x,y,r*.97,contrast(c),680,zh,'center',0,r*1.6)
}
function iconAt(key,x,y,s,c,t){
 move(x,y,s,()=>{
  if(key==='chair'){
   const shadow=rgba(fg,.10),wood='#935537',woodD='#643d2d';
   ctx.beginPath();ctx.ellipse(2,50,46,8,0,0,tau);ctx.fillStyle=shadow;ctx.fill();
   for(const [a,b] of [[-34,-6],[16,9],[36,-3],[-9,19]])line(a,b,a*1.09,b+35,woodD,7);
   for(const x of [-34,13])line(x,-8+x*.2,x,-46+x*.2,wood,6);
   polygon([[-36,-58],[14,-48],[14,-21],[-36,-31]],shade(c,.78),woodD,2);
   polygon([[-36,-58],[14,-48],[20,-52],[-29,-62]],shade(c,1.25),woodD,2);
   polygon([[14,-48],[20,-52],[20,-25],[14,-21]],wood,woodD,2);
   line(-29,-51,6,-44,rgba('#ffffff',.38),3);
   polygon([[-38,-5],[14,-15],[40,-1],[-8,15]],c,woodD,2);
   polygon([[-38,-5],[-8,15],[-8,23],[-38,3]],shade(c,.76),woodD,2);
   polygon([[-8,15],[40,-1],[40,7],[-8,23]],shade(c,.56),woodD,2);
   line(-30,-4,-8,10,rgba('#ffffff',.66),2.6)
  }else if(key==='coin'){
   circleBadge(0,0,42,'$',c)
  }else if(key==='file'){
   box(-35,-43,70,86,8,c);for(let i=0;i<3;i++)line(-22,-18+i*18,18-6*i,-18+i*18,contrast(c),5)
  }else if(key==='light'){
   dot(0,-10,30,c);box(-14,14,28,13,3,c);line(-9,34,9,34,fg,5);
   for(let i=-2;i<=2;i++){const a=i*.74;line(39*Math.sin(a),-10-39*Math.cos(a),49*Math.sin(a),-10-49*Math.cos(a),c,4)}
  }else if(key==='network'){
   for(let i=0;i<5;i++){const a=i*tau/5+t*.22;line(0,0,38*Math.cos(a),38*Math.sin(a),c,4);dot(38*Math.cos(a),38*Math.sin(a),9,c)}dot(0,0,16,c)
  }else if(key==='wave'){
   for(let i=0;i<9;i++){let h=10+25*(1+Math.sin(1.42*i+t*6))*.5;line(-40+i*10,-h,-40+i*10,h,c,5)}
  }else if(key==='gear'){
   ctx.rotate(t*.7);for(let i=0;i<8;i++){box(-7,-43,14,21,2,c);ctx.rotate(PI/4)}dot(0,0,34,c);dot(0,0,15,bg);
  }else{dot(0,0,37,c);arc(0,0,44,t,t+2.8,c,3);dot(0,0,13,bg)}
 })
}
function comparison(t){
 const [a,b]=S.values,h=Math.max(a,b),ratio=S.factor,d=S.delta;
 const bars=S.beats?.bars?t0(S.beats.bars):duration*.18,second=S.beats?.second?t0(S.beats.second):duration*.35,
 grid=S.beats?.grid?t0(S.beats.grid):duration*.56,fill=S.beats?.fill?t0(S.beats.fill):duration*.66,
 answer=S.beats?.answer?t0(S.beats.answer):duration*.82;
 const isGrid=ratio&&ratio<=24&&Number.isInteger(ratio)&&ratio>1;
 const transition=go(t,bars-.55,.68),p=go(t,grid-.38,.52);
 const unit=S.unit, heading=t<bars?num(h)+' '+unit:t<grid?(S.clip?'剪一条片':'逐项对比'):isGrid?(S.clip?(S.windowLabel||'同样时长'):'同量换算'):'相差多少';
 const done=t>=answer;
 header(S.title,unit,heading,t<bars?'？':!done?num(t<second?a:b):isGrid?num(ratio)+' 倍':num(d),t<bars?(S.clip?'能剪几条':'能分几份'):!done?(t<second?S.labels[0]:S.labels[1]):isGrid?(S.clip?'理论产量比':'数量之比'):'两项差值',t<second?gold:red);
 plot(()=>{
   on(1-transition,()=>{
     const x=510,y=956,R=266*(1-transition*.2);
     const q=soft(t/Math.max(.3,bars-.8));
     dot(x,y,R+37,rgba(red,.065));arc(x,y,R,0,tau,rgba(fg,.12),20);
     arc(x,y,R,-PI/2,-PI/2+tau*(.04+.96*q),red,21);
     for(let i=0;i<60;i++){
       const a=i*tau/60,L=i%5?8:20;
       line(x+(R-24)*Math.cos(a),y+(R-24)*Math.sin(a),x+(R-24-L)*Math.cos(a),y+(R-24-L)*Math.sin(a),rgba(fg,i%5?.25:.78),i%5?2:4)
     }
     circleBadge(x,y-124,35,'▶',red);type(num(h),x,y+3,138,fg,720,face,'center',-4,360);
     type(unit,x,y+118,41,red,580,zh,'center',1,322);
     dot(x+R*Math.cos(-PI/2+tau*(.04+.96*q)),y+R*Math.sin(-PI/2+tau*(.04+.96*q)),13,fg)
   });
   on(transition*(1-p),()=>{
     for(let i=0;i<4;i++){
       let y=1196-i*158;line(226,y,862,y,rgba(fg,.23),2,[6,7]);number(num(h*i/3),207,y,30,mist,'right',530,94)
     }
     [a,b].forEach((v,i)=>{
       const x=i?710:391,q=go(t,i?second:bars-.4,i?1.55:1.78),c=i?red:gold;
       const hh=474*q*v/h,top=1196-hh;
       on(i?go(t,second-.38,.55):1,()=>{
         if(hh>0){
           box(x-95,top,190,hh,Math.min(8,hh/2),grad(x,top,x,1196,c,rgba(c,.62)));
           if(isGrid&&v===h)for(let j=1;j<ratio;j++){
             const yy=1196-j*474/ratio;if(yy>top+3)line(x-94,yy,x+94,yy,bg,4)
           }
           line(x-86,top,x+86,top,c,5)
         }
         type(num(Math.round(q*v*100)/100,Number.isInteger(v)?0:2),x,top-58,79,c,700,face,'center',-2,256);
         type(S.labels[i],x,1261,41,fg,610,zh,'center',0,301)
       });
     })
   });
   on(p,()=>{
     const top=662,x=126,width=755;
     [a,b].forEach((v,i)=>{
        const y=top+i*146,c=i?red:gold;
        type(S.labels[i],x,y,38,fg,600,zh,'left',.3,389);
        type(num(v)+' '+unit,883,y,41,c,680,zh,'right',0,330);
        box(x,y+37,width,37,5,rgba(fg,.09));
        if(v)box(x,y+37,width*v/h,37,5,c)
     });
     if(isGrid){
       const cols=ratio<=6?ratio:Math.ceil(ratio/(ratio>16?4:ratio>8?3:2)),rows=Math.ceil(ratio/cols);
       const ww=width/cols,hh=343/rows;
       const progress=go(t,fill,Math.max(.55,answer-fill+.85));
       for(let i=0;i<ratio;i++){
         const X=x+(i%cols)*ww,Y=957+Math.floor(i/cols)*hh;
         const v=sat(1+progress*(ratio-1)-i),c=a>b?red:gold;
         box(X,Y,ww-10,hh-10,10,rgba(c,.11));box(X,Y,ww-10,hh-10,10,rgba(c,.25),2);
         on(v,()=>move(X+(ww-10)/2,Y+(hh-10)/2,.74+.26*out(v),()=>{
           box(-ww/2+5,-hh/2+5,ww-10,hh-10,10,c);
           if(S.clip){polygon([[-ww*.36,-13],[-ww*.36,13],[-ww*.36+21,0]],contrast(c))}
           type(String(i+1).padStart(2,'0'),S.clip?13:0,0,Math.min(50,hh*.53),contrast(c),690,face,'center',0,ww*.55)
         }))
       }
     }else{
       type(num(h)+' − '+num(Math.min(a,b)),X,1037,61,fg,650,face);
       type('= '+num(d*go(t,grid,.96))+' '+unit,X,1200,89,red,730,zh)
     }
   })
 })
}
function convert(t){
 const n=S.quantity,A=beat('goods',2),B=beat('total',4),C=beat('before',5),D=beat('amount',6),E=beat('shift',7),F=beat('after',8),G=beat('changed',9),H=beat('wrap',at.length);
 const [r1,r2]=S.rates,[u,v]=S.outcomes,p=go(t,F,1.1),change=go(t,G-.12,1.07);
 const unit=S.unit,price=S.price,currency=S.base;
 header(S.title,'换算示意',t<A?'同一批货':t<C?'本币计价':'折成'+unit,
   t<A?'？':t<B?n+(S.counter||'件'):num(S.total)+' '+currency,t<A?'总量变了吗':t<B?S.object:'本币总额不变',t>=C?gold:red);
 plot(()=>{
    const q=go(t,A-.2,.74),cols=n>5?Math.ceil(n/2):n,step=685/cols;
    const shrink=go(t,C-.58,.82);
    on(1-q,()=>{
      iconAt(S.symbol||'file',292,891,2.78,red,t);
      arrow([455,891],[589,891],gold,7,.77+.23*Math.cos(t*3));
      move(716,891+7*Math.sin(t*2),1,()=>circleBadge(0,0,102,'$',gold));
      type(S.object+'没少，金额怎么变了？',X,1153,53,fg,640,zh)
    });
    on(q,()=>{
      for(let i=0;i<n;i++){
         const r=i<cols?0:1;
         const max=r?n-cols:cols;
         const x=510+((i%cols)-(max-1)*.5)*step,y=790+r*202;
         const progress=go(t,A+i*.23,.42);
         const u=mix(x,510+(i-(n-1)*.5)*Math.min(108,762/n),shrink),Y=mix(y,703,shrink);
         const scale=mix(Math.min(1.58,step/98),Math.min(.96,728/n/90),shrink);
         const pop=go(t,H+i*.125,.44);
         on(progress,()=>iconAt(S.symbol||'file',u,Y-26*Math.sin(pop*PI)+27*(1-progress),scale*(.68+.32*progress),i%2?'#e69d54':'#ecb76b',t));
      }
      on(1-shrink,()=>{
        type(num(price)+' '+currency+' × '+n,X,1147,61,fg,630);
        on(go(t,B,.48),()=>type('= '+num(S.total)+' '+currency,X,1255,82,red,690,zh))
      })
    });
    on(shrink,()=>{
      const y=866;
      type(num(S.total),257,y,83,fg,680,face);type(currency,259,945,37,fg,530);
      const b=go(t,E,.44)*(1-change);
      circleBadge(508,y,67+6*Math.sin(t*5)*b,'÷',red);
      type(num(mix(r1,r2,p)),749,y,85,red,700,face);
      type(currency+' / '+unit,751,945,32,red,550);
      for(let i=0;i<26;i++){
        const moveX=(i/26+t*.51)%1;
        dot(414+moveX*184,1011,2+Math.sin(PI*moveX)*2.5,rgba(gold,.3+.5*moveX))
      }
      const pos=go(t,D-.2,.68)*(1-.85*Math.sin(PI*p));
      on(pos,()=>{
        const result=S.total/mix(r1,r2,p);
        box(145,1064,720,135,29,rgba(gold,.105));box(145,1064,720,135,29,rgba(gold,.4),2);
        circleBadge(231,1131,43,'=',gold);
        type(num(result,2)+' '+unit,563,1131,73,gold,680,zh,'center',0,515);
        const track=704,xx=157;
        line(xx,1246,xx+track,1246,rgba(mist,.33),4);
        const w=track*result/Math.max(u,v);
        for(let j=0;j<=20;j++){let x=xx+track*j/20;line(x,1246,x,1246+(j%5?11:25),mist,2)}
        line(xx,1246,xx+w,1246,gold,6);
        polygon([[xx+w-11,1216],[xx+w+11,1216],[xx+w,1236]],red);
        on(change,()=>type(num(u)+'  →  '+num(v)+' '+unit,X,1304,35,fg,620))
      })
    })
 })
}
function dissect(t){
 const [a,b]=S.legs,L=a+b,m=560/L,side=Math.hypot(a,b),start=beat('show',2),legs=beat('legs',3),corners=beat('corners',4),
 mid=beat('central',5),label=beat('side',7),shift=beat('rearrange',8),areas=beat('areas',10),
 one=beat('first',11),two=beat('second',12),sum=beat('sum',13),end=beat('answer',14);
 const before=go(t,start-.43,.52),join=go(t,corners-.38,1.18),p=go(t,shift+.15,Math.max(.92,Math.min(2.1,areas-shift-.28)));
 const eq=(Number.isInteger(side)?num(side):'√'+S.area);
 header(S.title,'几何证明',t<shift?'c² = ?':t<sum?'面积守恒':'c² = '+S.area,t<legs?'4 块':t<shift?a+' 和 '+b:t<one?'不变':t<two?a+'²':t<sum?b+'²':t<end?String(S.area):'c = '+eq,
        t<legs?'全等三角形':t<shift?'两条直角边':t<one?'留白总面积':t<two?'左上角':t<sum?'右下角':t<end?'面积之和':'斜边长');
 plot(()=>{
   const left=231,top=677;
   const st=[[0,0],[L,0],[L,L],[0,L]],dest=[[0,a],[L,0],[a,L],[a,a]];
   const cs=['#5fb7b1','#6f9ed7','#91cba3','#a78acb'];
   function tile(i,x,y,scale,hint){
     move(x,y,scale,()=>{
        ctx.rotate(i*PI/2);
        const ps=[[0,0],[a*m,0],[0,b*m]];
        polygon(ps.map(([u,v])=>[u+3,v+7]),rgba(fg,.18));
        polygon(ps,cs[i],fg,4);
        path([[19,0],[19,19],[0,19]],fg,3);
        line(22,9,a*m-23,9,rgba('#ffffff',.62),3);
        if(hint){
          line(a*m,0,0,b*m,red,6);dot(0,0,5.1,fg);
          type(a,a*m*.5,-29,40,fg,670,face);type(b,-31,b*m*.5,40,fg,670,face);
          type('c',a*m*.53+19,b*m*.54+14,46,red,700,face)
        }
     })
   }
   on(1-before,()=>tile(0,X-a*m*.76,955-b*m*.67,1.42,true));
   on(before,()=>{
     on(join,()=>{
       box(left-5,top-5,570,570,6,'#fffdfa');box(left-5,top-5,570,570,6,fg,5);
       const up=go(t,mid-.16,.63)*(1-p);
       on(up,()=>{
         const ps=[[a,0],[L,a],[b,L],[0,b]].map(([x,y])=>[left+x*m,top+y*m]);
         polygon(ps,'#ffdc8e');
         for(let i=0;i<4;i++){
            const [x,y]=ps[i],[u,v]=ps[(i+1)%4];
            const f=go(t,mid+.45*i,.58);if(f>0)line(x,y,mix(x,u,f),mix(y,v,f),red,8);
         }
         type('c²',511,960,111+2*Math.sin(t*4),'#843c23',690,face);
         on(go(t,label,.52),()=>{const x=left+(a+L)*m/2-13,y=top+a*m/2+38;circleBadge(x,y,31,'c',red)})
       });
       on(p,()=>{
         const q1=go(t,one,.54),q2=go(t,two,.54);
         for(const [v,x,y,c,q] of [[a,left,top,red,q1],[b,left+a*m,top+a*m,gold,q2]]){
           box(x,y,v*m,v*m,0,rgba(c,.11+.16*q));
           if(v<14)for(let j=1;j<v;j++){
              line(x+j*m,y,x+j*m,y+v*m,rgba(fg,.13),2);
              line(x,y+j*m,x+v*m,y+j*m,rgba(fg,.13),2)
           }
           let size=Math.min(v*m*.4,83);
           type(q>.5?(t>=sum?String(v*v):v+'²'):'?',x+v*m/2,y+v*m/2,size*(1+.17*Math.sin(q*PI)),c,720,face)
         }
       })
     });
     for(const i of [0,2,3,1]){
        const scale=mix(.79,1,join),dx=(i===0||i===3)?-1:1,dy=i<2?-1:1;
        const x=left+mix(st[i][0],dest[i][0],p)*m+dx*26*(1-join);
        const y=top+mix(st[i][1],dest[i][1],p)*m+dy*12*(1-join);
        on(go(t,start-.34+i*.28,.49),()=>tile(i,x,y,scale,false));
     }
     on(go(t,legs-.1,.45)*(1-join),()=>{
       type(a,left+74,top-46,38,fg,680,face);type(b,left-63,top+115,42,fg,680,face);
       type('c',left+a*m*.41,top+b*m*.48,49,red,700,face)
     });
     if(t>=mid&&t<shift)on(go(t,mid,.55),()=>type('四条斜边等长，相邻夹角 90°',511,1301,35,fg,610));
     if(t>=shift)on(go(t,shift,.35),()=>type(t<one?'外框面积 − 四个三角形的面积':a+'² + '+b+'² = '+(t>=sum?S.area:'c²'),511,1301,43,fg,660));
   })
 })
}
function chain(t){
 const d=S.steps,now=d[scene],p=go(t,at[scene],Math.min(.92,(cues[scene].end-at[scene])*.82));
 header(S.title,'原理解说',now.label,(scene+1)+' / '+d.length,now.actionLabel||'变化过程');
 plot(()=>{
   const x=508,y=950;
   const from=scene?d[scene-1]:now;
   const action=now.action;
   const starts=action==='merge'?[-1,1]:[0],ends=action==='split'?[-1,1]:[0];
   for(const i of starts)for(const j of ends){
     let a=[287,y+i*160],b=[724,y+j*160];
     arrow([a[0]+81,a[1]],[b[0]-83,b[1]],mist,4,.6+.4*p);
     for(let k=0;k<5;k++){
       let f=(t*.62+k/5)%1;
       if(!(action==='filter'&&k%2&&f>.5))dot(mix(a[0]+100,b[0]-100,f),mix(a[1],b[1],f),8,k%2?gold:red)
     }
     iconAt(from.icon,...a,1.3,gold,t);iconAt(now.icon,...b,1.25+.24*p+.05*Math.sin(t*3),red,t);
   }
   if(action==='filter')for(let j=-3;j<=3;j++)box(x-10,y+30*j,20,17,3,fg);
   if(action==='pulse')arc(724,y,79+55*(t%1),0,tau,rgba(red,1-t%1),4);
   type(now.input||from.label,285,1231,37,fg,600,zh,'center',0,328);
   type(now.output||now.label,724,1231,37,red,620,zh,'center',0,328)
 })
}
