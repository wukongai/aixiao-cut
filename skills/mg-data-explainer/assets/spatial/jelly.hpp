
// Parametric swimming scyphozoa. Surface, oral arms and marginal tentacles have
// different responses to a travelling contraction. The latent field below is a
// teaching metaphor, not a sample from a denoiser.
struct Medusa{
 float t,sc,tilt,yaw,twist,cycle,ocean,train,brightness,bellAmp,tailAmp;P anchor;
 P X(P a)const{return rz(rx(ry(a,yaw),tilt),twist)*sc+anchor;}
 P rim(float a,float j)const{
    float v=j*1.79f,k=sinf(v),beat=sinf(cycle-.94f*j*j),w=powf(j,6.f);
    float r=.549f*k*(1+.137f*beat-.067f*ocean+.013f*cosf(16*a)*k+.021f*sin(8*a+.6f)*w);
    r+=w*(.015f*cosf(32*a)+.009f*sinf(16*a+cycle));
    float z=.216f+.455f*cosf(v)*(1.-.13f*beat+.14f*ocean)+.033f*beat;
    z+=w*(.028f*cosf(16*a+beat*.7f)+.009f*cosf(32*a)+.019f*cosf(8*a+beat));
    return p(cosf(a)*r,z,sinf(a)*r);
 }
 P tint(float a,float j)const{
    P c=mixc(p(.13,.09,.64),p(.057,.81,1.26),.5+.45*cosf(a*4.-.7*j+t*.6));
    c=mixc(c,p(.82,.125,.645),sat(.37f+.65f*cosf(3*a+3*j+t*.8)));
    c=mixc(c,p(.04,.8,1.18),ocean*.78f);
    c=mixc(c,p(1.52,.31,.035),train*.93f);
    return c;
 }
 P filament(float a,float x,float strand,float length,bool wide)const{
    P start=rim(a,1);
    float l=x*length;
    if(wide){start=p(cosf(a)*.15,.179,sinf(a)*.15);}
    float sway=sin(l*6.-t*2.2+cosf(a)*1.11);
    float bend=.05f*l+.095f*l*sinf(l*5.98-t*1.43+strand*.76);
    float r=simd_length(start.xz)*(.98f-(wide?.38f:.59f)*x+.134f*sway*x);
    float phi=a+.83f*l+.35f*x*sin(t+strand+4*l);
    float rip=x*.018f*cosf(l*12.71+strand*t*.11);
    return p(cosf(phi)*r+bend+.082*l*sway+rip+.046f*l*l,-l+start.y+.046f*sinf(6*l+cycle)*x,sinf(phi)*r+.074f*l*cosf(l*4.71+strand*.54+t));
 }
 void paint(bool lite){
    float pulse=sin(cycle),amp=brightness*bellAmp;
    if(amp<.0001)return;
    int K=lite?144:384, J=lite?28:68;
    vector<V> prev(K+1),cur(K+1);
    for(int j=0;j<=J;j++){
       float s=float(j)/J;
       for(int i=0;i<=K;i++){
          float a=tw*i/K;
          P b=rim(a,s),pos=X(b);
          P norm=uni(X(b+p(0,.213f*cosf(1.82f*s),0)+p(b.x,0,b.z)*.4f)-pos);
          float edge=powf(1-fabsf(simd_dot(norm,uni(p(0,0,3.7)-pos))),2.34f);
          float rib=powf(.5f+.5f*cosf(32*a+.7f*sin(s*8.+cycle)+sinf(a*8)),6.f);
          float sheen=powf(sat(simd_dot(norm,uni(p(-.55,.71,.59)))),44.);
          float rings=powf(.5f+.5f*cosf(s*99+.4*cosf(a*16)),6.);
          P base=tint(a,s)*(.029f+.022f*rings+.078f*rib*e(0,.74,s)+.084f*(1.-s));
          P c=base+mixc(frost,tint(a,s),.51f)*(.4f*edge+.22f*powf(s,19.f))+(white+frost)*(.27f*sheen);
          cur[i]={q(pos),q(c*amp),Q{}};
          if(i&&j){
            const V g[6]={cur[i-1],cur[i],prev[i],prev[i-1],cur[i-1],prev[i]};
            film.insert(film.end(),g,g+6);
          }
          if(j==J){
             float glow=.42f+.4f*cosf(16*a);
             point(pos,mixc(tint(a,s),sun,.45f*(1-ocean))*(.31f+glow)*amp,.028f*sc);
             if(i%(K/16)==0)star(pos,.091f*sc,(sun*(1-ocean)+aqua*(ocean+.25f))*amp);
          }
       }
       cur.swap(prev);
    }
    // Luminous radial canals, branching filaments and cnidocyte specks.
    for(int i=0;i<32;i++){
       float a=tw*i/32;
       P old;
       for(int j=0;j<=65;j++){
          float s=.024f+.975f*(j/65.f),q=a+.039f*sinf(s*7+i*7+cycle*.35f);
          P z=X(rim(q,s)),c=(i%4==0?mixc(sun,white,.17):mixc(frost,tint(a,s),.3))*(amp*(.23f+.37f*s));
          if(j)line3(old,z,sc*(i%4==0?.0024f:.00155f),c);
          if(j%5==3)point(z,c,.009f*sc);
          old=z;
       }
    }
    for(int i=0;i<(lite?580:6100);i++){
       float a=h(i+1180)*tw,v=sqrtf(h(i+450));
       P z=X(rim(a,v));
       float s=h(i+24115);
       point(z,(i%4==1?mixc(white,sun,1-ocean):tint(a,v))*(amp*(.054f+1.15f*s*s)),(.002f+.008f*s)*sc);
    }
    for(int k=0;k<4;k++){
       float a=k*tw/4.f+t*.12f;
       P old;
       for(int j=0;j<=84;j++){
          float s=tw*j/84.f;
          P b=ry(p(.151+.082*cosf(s),.421+.046*sinf(s+.5)-.021*pulse,.064*sinf(s)),a);
          P z=X(b),col=mixc(p(1.65,.46,.069),p(.36,1.23,1.8),ocean)*amp;
          if(j)line3(old,z,.005f*sc,col*.59f);
          point(z,col*.045f,.052f*sc);old=z;
       }
    }
    point(X(p(0,.36,0)),mixc(rose,aqua,ocean)*.13f*amp,.65f*sc);
    float power=brightness*tailAmp;
    if(power<.0001)return;
    // Four ruffled oral arms, modeled as folded ribbons with translucent edges.
    for(int i=0;i<8;i++){
       float a=i*2.4f;
       P lo,hi;
       int jmax=lite?72:226;
       for(int j=0;j<=jmax;j++){
          float x=float(j)/jmax;
          float r=117*x+i*12+t*2.;
          float width=(.055f+.019f*cosf(r)+.008f*sinf(224*x))*(1-x*x);
          P v=filament(a,x,i,1.04f+.185f*cos(i),true);
          v+=p(cosf(r),sinf(r),sinf(r*1.37))*.012f*(1-x);
          P off=p(cosf(.24f*r),sinf(r)*.51f,sinf(.18f*r))*width;
          P l=X(v-off),h1=X(v+off);
          P col=mixc(mixc(rose,frost,ocean),tint(a,x),.49f)*power*(1-x);
          if(j){
             quad(film,lo,hi,h1,l,col*(.023f+.039f*(.5f+.5f*sinf(r*.26))),p(0,0,1));
             line3(lo,l,.002f*sc,col*.36f);
             line3(hi,h1,.0017f*sc,col*.28f);
          }
          point(l,col*.52f,.014f*sc);lo=l;hi=h1;
       }
    }
    int count=lite?29:74;
    for(int i=0;i<count;i++){
       float a=tw*(i+.51f*h(i))/count,sz=.31f+1.10f*h(i+37);
       P old;
       int m=lite?64:133;
       for(int j=0;j<=m;j++){
          float x=float(j)/m;
          P z=X(filament(a,x,i*1.1,sz,false));
          float lit=bell(fr(.46f*t+i*.61f)*1.4f-.2f,.073f,x);
          P col=mixc(tint(a,x),mixc(sun,aqua,ocean),i%5==2?.85f:.13f)*(.85f+1.09f*lit)*power*(1-x*.92f);
          if(j)line3(old,z,sc*(.001f+.0018f*h(i))*(1-.71f*x),col);
          if((j+i)%5==0)point(z,col,.0074f*sc);
          if(lit>.77f)point(z,white*.18f*lit*power,.011f*sc);
          old=z;
       }
    }
 }
};
void makeAI(){
 const float f=phase,t=timeS;
 float split=e(5.88f,6.68f,f)*(1-e(7.63f,8.08f,f));
 float orb=e(8.11f,8.91f,f)*(1-e(11.38f,13.02f,f))+e(15.09f,15.94f,f)*(1-e(16.73f,17.78f,f));
 float sea=e(16.68,17.53,f), train=e(3.9,4.78,f)*(1-e(7.5,8.3,f));
 float open=1-e(2.03,3.07,f), teach=e(3.87,4.85,f)*(1-e(5.32,6.72,f))+.038f*bell(7.56,.54,f);
 float last=e(16.82,18.18,f);
 float form=e(9.87f,12.99f,f)*(1-e(15.06,15.94,f));
 float progress=sat(open+teach+form+last);
 float coast=1-progress;
 float reveal=e(11.48f,13.27f,f)*(1-e(15.04,15.72,f)),hairs=e(13.29,14.39,f)*(1-e(15.02,15.65,f));
 float opaqueBell=sat(powf(open,1.3f)+teach*teach+reveal+e(17.38,18.17,f));
 float opaqueArms=sat(powf(open,1.7f)+teach*teach+hairs+e(17.63,18.32,f));
 u.t.z=sea;u.e.x=lerp(coast*.87f,.95f,sat(split+orb));
 u.e.w=.095f*bell(9.33,1.44,f);u.r.x=.3f*bell(8.14,.12f,f);
 float zoom=1.056f+.05f*cosf(.83f*t)+.108f*bell(0,.52f,f)+.20f*bell(2.63,.54f,f)+.067f*bell(13.29,.64f,f)
         +.076f*bell(15.33,.72f,f)-.293f*train+.05f*sea;
 Medusa m={t,zoom,.27f*sinf(t*.51f)-.2f+.6f*train,.38f*t,.19f*cosf(.64f*t)-.35f+.78f*sea,2.4f*t,sea,train,1,opaqueBell,opaqueArms,p(-.056+.09f*sin(t*.52f),-.115f+.03f*sinf(2.36f*t)+.10f*train-.04f*sea-.05f*bell(2.58,.64,f),0)};
 float drive=.14f*e(1.88,3.4,f)+.125f*e(7.77,8.67,f)+.17f*e(12.56,13.7,f)+.1f*e(15,16.8,f);
 dust(t,2720,drive,(.59f+.35f*progress)*(1-.63f*(orb+split)),1.-sea);
 if(split>.005f){
   Medusa demo=m;demo.train=.21f;demo.sc=.621f;demo.twist=-.22f;demo.anchor=p(-.538,.122,0);
   demo.bellAmp=split*.79f;demo.tailAmp=split*.74f;demo.tilt=.081f;demo.paint(false);
   float flow=e(6.42f,7.18f,f)*(1-e(7.53f,8,f));
   for(int b=0;b<12;b++){
     P before=p(0,0);
     for(int k=0;k<=83;k++){
       float x=k/83.f,lift=sinf(PI_*x);
       float beat=24*x+t*2.3f+b*.77f;
       P cp=p(x-.538f,.075f+(.032f+.055f*h(b))*sinf(beat)+(h(b)*.21f-.1f),.15f*cosf(beat)+.24f)-p(0,.12f*lift,0);
       float k1=bell(fr(t*.83f+.025f*b),.115f,x);
       P col=mixc(frost,sun,x)*lift*flow;
       if(k)line3(before,cp,.0018f,col*(k1*.97f+.11f));
       point(cp,col*k1,.013f);before=cp;
     }
   }
 }
 if(orb>.005f){
   float motion=(f>14.98f?(t-beatTime(16)+beatTime(9)):t);
   float guide=e(9.91,11.78,f)*(1-e(13.37,14.66,f))+e(16.61,17.69,f);
   for(int j=0;j<21;j++){
     P prev;
     float b=j*1.247f;
     for(int i=0;i<=308;i++){
       float a=tw*i/308.f;
       float r=.59f+.093f*sinf(3*a+motion*.83f+j*.217f)+.024f*cosf(6*a+.76f*motion+j*.14f);
       P pos=rz(rx(p(r*cosf(a),r*sinf(a),.035f*sinf(a*6+motion+.3f*j)),.31f*sinf(.84f*motion)+.9f+.013f*j),motion*.42f+j*.31f);
       pos+=p(-.038f,-.095f,0);
       pos=mixc(pos,m.X(m.rim(a,j/21.f)),guide);
       P col=mixc(p(.043,.69,1.6),p(1.6,.21,.092),.5f+.5f*sinf(4*a+.09f*j+motion*.36f));
       float beam=powf(sat(cosf(a-.87f*motion+j*.28f)),36);
       col*=orb*(.062f+beam*.7f);
       if(i)line3(prev,pos,.0017f,col);
       if((i+7*j)%6==0)point(pos,col*1.13f,.009f+.006f*beam);
       prev=pos;
     }
   }
 }
 if(sea>.01||train>.25){
    for(int i=0;i<4;i++){
       Medusa tiny=m;float k=h(i+571);
       tiny.sc=.39f+.43f*k;tiny.anchor=p((i%2==0?-1.32:1.19)+.16f*sin(t*.42f+i*13),-1.56+i*.89+.18f*sinf(t*.8f+12*i),-1.3-2.7*h(i));
       tiny.brightness=.28f+.18f*k;tiny.tilt+=1.24f*k-.54f;tiny.twist+=h(i+79)-.5f;tiny.cycle+=12*k;
       tiny.yaw+=4*i;tiny.t+=2*i;tiny.paint(true);
    }
 }
 m.paint(false);
 float evidence=e(6.04,6.74,f)*(1-e(7.48,8.12,f));
 float hidden=sat(1-opaqueBell+.48f*bell(13.46,.61,f));
 float movement=sat(1-progress)*progress*4;
 if(hidden<.002f&&opaqueArms>.999f)return;
 // A fixed latent seed is viewed identically before either generation.
 float clock=(f>14.98f?(t-beatTime(16)+beatTime(9)):t);
 float seedClock=clock;
 if(f>8.7f&&f<10.f)seedClock=lerp(clock,beatTime(9),bell(9,.63,f));
 float a=seedClock*.294f;
 // The two coloured strands share the trajectory of the same words.
 // They are illustrative guidance and not an attention-map readout.
 float driveText=e(10,10.62,f)*(1-e(12.64,13.13,f))+.84f*e(16.54,16.86,f)*(1-e(17.56,18.03,f));
 if(driveText>.002){
  for(int side=0;side<2;side++){
   P origin=p(side==0?-.235:.34,.728,.04);
   P c=side==0?(f>15?aqua:sun):p(.85,.61,1.88);
   point(origin,c*.74f*driveText,.09f);
   for(int k=0;k<7;k++){
    float q=h(k*6+11*side),j=(side==0?1:-1),speed=f>16?1.28f:.55f;
    P before;
    for(int n=0;n<112;n++){
     float x=n/111.f;
     float w=9*x+q*1.3+t;
     P end=m.X(m.rim(j*1.44+1.*k+timeS*.58,.59+.36*cos(q*6.+timeS)));
     P r=mixc(origin,end,x)+sinf(x*PI_)*p(j*(-.48+.24*cosf(w)),.121*sinf(w),.17+.3f*q);
     float on=bell(x, .109f,fr(speed*t+q*.115f)*1.52-.22)+.42f*bell(x,.16f,fr(speed*t+.51f+q*.145f)*1.6-.31);
     P col=c*driveText*(.041f+.48f*on);
     if(n)line3(before,r,.0016,col);
     if(n%2==0)point(r,col,.009f+.005f*on);
     before=r;
    }
   }
  }
 }
 float plunge=bell(3.77,.48,f)*.89f+bell(8.16,.42f,f)*1.2f+bell(15.64,.27,f)*.27f;
 for(int i=0;i<38000;i++){
   float p1=h(i+1602u),p2=h(i+71402u),p3=h(i+57170u),p4=h(i+302190u),p5=h(i+72011u);
   float angle=tw*p1,rad=powf(p2,.435f);
   float ex=(1.-.4*rad)*.38f;
   P base=p(rad*cosf(angle),rad*sinf(angle),(p3-.5f)*1.72f);
   float ang=a+sin(base.x*3+base.z*3+a)*.56+base.y*1.22;
   P r=rz(ry(base,ang),sin(a+base.z)*.66f+.21f*a);
   r.y+=.102f*cosf(3*r.x+2.87f*r.z+2*a);
   r.z+=.15f*sinf(5*r.y-4*r.x+a);
   float left=e(.73,1,p2),s=1+.063f*cosf(4*ang+a)+.26f*left;
   r*=p(.876f*s,.854f*s,1.21f*s)*(1+.53f*plunge);r.z+=plunge;
   if(orb>.001f){
      float angle2=angle+.56f*sinf(a+4*p3)+a;
      float z=p3*2-1,rad2=sqrtf(1-z*z);
      float rad1=powf(.094f+.906f*p2,.384f)*(.61f+.112f*sinf(3*angle2+5*z+2*a)+.061f*cosf(z*11+2*a+4*angle2));
      P v=ry(rz(p(rad2*cosf(angle2),rad2*sinf(angle2),z)*rad1,sinf(z*3+a)*1.12f),2*a);
      v+=p(-.038f,-.095f,.018f);
      r=mixc(r,v,orb);
   }
   float factor=(i%10>=6?e(.14f,1.f,progress):progress);
   if(f>10&&f<15&&i%10>=6)factor*=e(11.58,14.25,f);
   float isFloat=e(.88f,1,p5)*(1-progress);
   r*=1+isFloat*(.6f+.47f*sinf(a*2+p2));
   P b=r;
   if(factor>0){
     float phi=p4*tw;
     if(i%10<6)b=m.X(m.rim(phi,sqrtf(p5)));
     else b=m.X(m.filament(phi,p5,24*p2,.65f+.58f*p3,i%10==9));
   }
   P cur=mixc(r,b,factor);
   cur+=p(cosf(angle+ang),sinf(ang+angle),sinf(angle+2*a))*(movement*(p2-.5f)*.39f);
   float spectral=.5f+.5f*sinf(2.44f*r.x-3.5f*r.y+1.82f*r.z+.34f*a+.84f*cosf(4*r.x+a));
   P shade=mixc(mixc(orchid,aqua,sat(spectral*2)),mixc(rose,sun,spectral),e(.32,.94,spectral));
   shade=mixc(shade,m.tint(p4*tw,p5),factor);
   if(i%11==4)shade=mixc(shade,white,.46f);
   if(evidence>0){
     float find=e(.62f,.84f,p4);
     shade=mixc(shade,sun,evidence*find);
     shade*=1.-evidence*(1-find)*.79f;
     cur+=uni(r)*.39f*evidence*find;
   }
   if(split>.001f){
     bool right=p4>.405f;
     P predict=p((right?.421f:-.538f),.043f,0);
     float visible=e(6.14f,6.99f,f);
     P v=uni(r)*(.365f*powf(p2,.45f))*(1+.081f*cosf(6*angle+2*a));
     v=ry(v,t*1.1f);v.y*=right?1.f:1.28f;
     cur=mixc(cur,predict+v,split);
     shade=mixc(shade,(right?mixc(sun,rose,.61f*p1):mixc(orchid,frost,p4))*(right?.88f*visible:2.24f),split);
   }
   float focus=e(.68,1.37,abs(cur.z-.13f));
   float glimmer=.48f+.52f*cosf(2*seedClock+143*p4);
   float power=(.049f+.58f*p4*p4*p4*p4)*(.64f+.62f*glimmer)*hidden*(1-.86f*focus)*(1-.27f*split+.26f*orb);
   float d=(.0035f+.014f*p3*p3)*(1+2.9f*focus)*(1-.29f*split);
   point(cur,shade*power,d,focus>.59?1:0);
   if(i%23==7)point(cur,shade*(hidden*.0067f*(1-.73f*split)),.098f+.08f*p4);
   if(i%397==9)star(cur,.055f+.066f*p4,shade*power*1.28f);
 }
}
