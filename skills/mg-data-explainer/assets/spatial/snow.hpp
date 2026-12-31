
// Hexagonal ice. The molecular view is one corrugated bilayer projected down
// the c axis. Six-rings in one of the three colours tile the O sites once.
// Each oxygen points one H along the ring; the other points towards a neighbour
// on the next ring or toward the neighbouring layer outside the cutaway.
void sphere(P center,float radius,P tone,int n=18){
 if(radius<.001f)return;
 V ring[104],now[104];int bands=n*2;
 for(int j=0;j<=n;j++){
  float a=PI_*(j/float(n)-.5f);
  float s=sinf(a),c=cosf(a);
  for(int i=0;i<=bands;i++){
    float d=tw*i/bands;P normal=p(c*cosf(d),s,c*sinf(d));
    now[i]={q(center+normal*radius),q(tone),q(normal,1)};
    if(j&&i){
      opaque.push_back(now[i-1]);opaque.push_back(now[i]);opaque.push_back(ring[i]);
      opaque.push_back(ring[i]);opaque.push_back(ring[i-1]);opaque.push_back(now[i-1]);
    }
  }
  memcpy(ring,now,(bands+1)*sizeof(V));
 }
}
void rod(P a,P b,float rad,P tint){
 P z=uni(b-a),perp=uni(simd_cross(z,abs(z.x)>.8f?p(0,0,1):p(1,0,0))),side=simd_cross(z,perp);
 P v=perp;
 for(int i=1;i<=10;i++){
    P w=perp*cosf(tw*i/10)+side*sinf(tw*i/10);
    quad(opaque,a+rad*v,b+rad*v,b+rad*w,a+rad*w,tint,uni(v+w),1);v=w;
 }
}
void water(P O,P va,P vb,float s,float a,P color=white){
 if(s<.01f)return;
 int n=s>.98?34:(s>.24?16:(s>.12?9:6));
 va=uni(va);vb=uni(vb);
 P h1=uni(va+vb*.045f),h2=uni(vb+va*.045f);
 P hot=mixc(p(.76,.042,.021),p(1.52,.309,.058),a);
 sphere(O,.192f*s,hot,n);
 for(auto d:{h1,h2}){
    P H=O+d*(.368f*s);
    rod(O,H,.046f*s,p(.33,.415,.525));
    sphere(H,.104f*s,color*.716f,n>8?n-2:6);
 }
 if(a>.02f)point(O+p(0,0,.196f*s),sun*(.224f*a),.76f*s);
}
struct Crystal{
 float sc,yaw,pitch,bank,t,progress,light;P pos;
 P tr(P s)const{return sc*rz(ry(rx(s,pitch),yaw),bank)+pos;}
 void facet(P a,P b,P c,P d,float k){
   a=tr(a);b=tr(b);c=tr(c);d=tr(d);
   P n=uni(simd_cross(b-a,d-a));
   quad(opaque,a,b,c,d,p(.05+.61*k,.23+.58*k,.35+.83*k),n,2);
 }
 void sheet(float r,float h1,float offset,float angle,float inner){
   for(int i=0;i<6;i++){
     float a=angle+i*tw/6,b=a+tw/6;
     P v0=radial(a,r),v1=radial(b,r),p0=radial(a,r*inner),p1=radial(b,r*inner);
     P low=p(0,0,offset-h1),hi=p(0,0,offset+h1);
     facet(v0+low,v1+low,v1+hi,v0+hi,.24);
     P l=hi+p(0,0,h1*.23);
     facet(v0+hi,v1+hi,p1+l,p0+l,.9);
     P apex=p(.0001,0,offset+h1*1.61);
     facet(p0+l,p1+l,apex*.999f+p0*.001f,apex*.999f+p1*.001f,.08);
     line3(tr(p0+l+p(0,0,.001)),tr(p1+l+p(0,0,.001)),.0022f*sc,aqua*.87);
   }
 }
 void spear(P root,float theta,float len,float width,float s,float lift,float key){
   if(s<.008)return;
   P x=radial(theta,s*len),y=radial(theta+PI_*.5f,width*sqrtf(s));
   float g=width*sqrtf(s);
   P rise=p(0,0,g*.84),hc=rise*.16f;
   root.z=lift;
   P top=root+x,front=top+hc,end=top-.094f*x+rise*1.07f,spine=root+.16f*x+rise,bot=front-1.3f*rise;
   for(int j:{-1,1}){
      P A=root+j*.64f*y,B=root+j*y+x*.18f,C=top-x*.13f+j*y*.69f;
      facet(A,B,spine,root+hc,key);
      facet(B,C,end,spine,j==1?.22f:.84f);
      facet(C,front,top-.018f*x+.19f*rise,end,.97);
      facet(B-rise,C-rise,C,B,.19);
      facet(C-rise,bot,front,C,.86);
      if(g>.009f){
        line3(tr(B+hc*.26f),tr(C+hc*.26f),sc*.0024f,aqua*.65f);
        P q1=spine+hc*.15f,q2=end+hc*.15f;
        line3(tr(q1),tr(q2),sc*.0019f,white*.82f);
      }
   }
   if(len>.14f)point(tr(end),frost*(.13f+.31f*key),sc*.044);
 }
 void grow(){
    float d=progress;
    sheet(.185,.024,0,0,.87);
    sheet(.126,.011,.037,0,.87);sheet(.091,.009,.056,PI_/6,.8);
    sheet(.072,.008,.073,0,.76);
    for(int i=0;i<6;i++){
      float r=tw*i/6;
      for(int side:{-1,1}){
        P m=radial(r,.082);
        P end=radial(r,.166);
        P bend=radial(r+side*.15,.123);
        P z=p(0,0,.082f);
        line3(tr(m+z),tr(bend+z),sc*.0018,frost*.53f);
        line3(tr(bend+z),tr(end+z),sc*.0017,white*.63f);
        line3(tr(radial(r+.03*side,.051)+p(0,0,.089)),tr(radial(r+.264*side,.058)+p(0,0,.089)),sc*.0018,aqua);
      }
    }
    for(int k=0;k<6;k++){
       float a=k*tw/6;
       // The main tip grows first. Side branches inherit its local coordinate frame.
       float main=e(.014f,.88f,d);
       float mlen=.823f*(1+.024f*cosf(2*k+.2f));P base=radial(a,.161f);
       spear(base,a,mlen,.037f,main,0,.84);
       P head=tr(base+radial(a,mlen*main));
       float sh=.37f+.57f*powf(.5f+.5f*sinf(t*3+12.721*k),6);
       float rim=light*e(0,.15,main);
       star(head,.138f*sc,(white+sun*.41f)*(sh+.81f*rim));
       if(light>.07f&&main>.08f){
         P z=tr(base+p(0,0,.042f));
         line3(z,head,.006f*sc,sun*rim*.76f);
         point(head,sun*.42f*rim,.134f*sc);
       }
       for(int j:{-1,1}){
         float b=a+j*tw/6;
         float branchLen[13]={.142,.062,.095,.168,.218,.122,.248,.256,.218,.18,.109,.074,.045};
         for(int i=0;i<13;i++){
           float r=.205f+.0595f*i;
           float growth=e(.12f+i*.046f,.39f+i*.049f+(i%3)*.032f,d)*e(r-.025,r+.045,.161+main*mlen);
           if(growth<.006)continue;
           float l=branchLen[i]*(1+.076f*sinf(12.813f*k+i*.96f+j*.5f));
           P at=radial(a,r);
           spear(at,b,l,.012f+.006f*(i%2),growth,.003f,.59f);
           if(l>.116f){
              for(int m=1;m<5;m++){
                float ng=e(.145f+.134f*m,.4f+.143f*m,growth);
                float arm=l*.17f*m;
                P ref=at+radial(b,arm);
                float sz=.033f+.051f*abs(cosf(1.417f*i+.9f*m));
                spear(ref,a,sz,.0058f,ng,.004f,.21f);
                if(i>4)spear(ref,b+j*tw/6,sz*.73f,.0053f,ng,.003f,.78f);
              }
           }
           if(l>.13f&&i!=0&&growth>.42f){
             P ll=at+radial(b,.76f*l*growth);
             spear(ll,b-j*PI_/3,.051f,.009f,e(.44,.86,growth),.004f,.4f);
             spear(ll,b+j*PI_/3,.031f,.006f,e(.48,.95,growth),.004f,.4f);
           }
           P v=tr(at+radial(b,growth*l));
           if(i%2==0)point(v,(white+frost*.7f)*(.3f+.33f*cosf(t*2.8+i+7*k)),.022f*sc);
           if((i+k)%5==3)star(v,.068f*sc,white*powf(sat(cosf(t*2.68f+k+i)),6));
         }
       }
       for(int i=0;i<34;i++){
         float r=.144+.024f*i;
         if(.16+main*mlen<r)continue;
         P seed=tr(radial(a+.027f*(h(i+622*k)-.5f),r)+p(0,0,.03));
         point(seed,white*(.1f+.52f*h(68*i)),sc*(.006f+.012f*h(i+777)));
       }
    }
 }
};
void bonds(P a,P b,float scale,float energy){
 P d=uni(b-a);
 float g=simd_length(b-a);
 for(int j=0;j<7;j++){
    P c=a+(g*(.463f+.051f*j))*d;
    P color=mixc(frost,sun,.18f+.82f*energy);
    point(c,color*(.86f+.45f*energy),scale*.055,3);
    point(c,color*.135f,scale*.096f);
 }
}
void makeIce(){
 float a=phase,t=timeS;
 float enter=e(4,4.95f,a),leave=e(11.72f,12.73f,a);
 float hidden=enter*(1-leave),fall=bell(4.61,.225f,a),blink=bell(12.39,.22,a);
 float shimmer=powf(.5+.5*cosf(t*.87f),4.);
 float yaw=.24f*sinf(t*.8);
 u.t.w=hidden;u.r.x=fall*3.16f+blink*1.1f;
 u.e.w=bell(7.3,1,t)*.21f;
 float drive=.46f*e(3.9,5.24,a)+.32f*e(10.9,12.68,a)+.08f*e(14.1,16.78,a);
 dust(t,2850,drive,1.14f-.46f*hidden,.45);
 for(int i=0;i<66;i++){
    float z=fr(h(i+711)+drive)*4.1f-1.44f;
    P pos=p((h(i+600)-.5f)*3+.1f*sinf(.7f*t+i),5.f*(fr(h(i+1000)-.041f*t)-.5f),z);
    point(pos,mixc(p(.04,.21,.31),p(.18,.093,.014),h(i*32))*powf(h(i+333),2.2f)*(.83+.41*cosf(.92*t+i))*(1-.77f*hidden),.036f+.098f*h(i+448),1);
 }
 if(a<4.66){
   float s=.796f+.115f*(1-e(0,1.3,a))+.037f*sinf(.85f*t)+8.5f*powf(e(4,4.69f,a),3.8);
   Crystal f{s,.42f*(1-e(0,.99,a))-.32f*e(2.25,3.91,a)+.043f*sinf(t),.94f*(1-e(-.22f,1.07f,a))+.14f*cosf(t*.98f)-.61f*enter,.49f+.24f*t+enter,t,1.f,bell(1.56,.48,a),p(-.037,-.038f*(1-e(0,1.24,a))-.038f,0)};
   f.grow();
   for(int k=0;k<6;k++){
     float gl=bell(1.07f+k*.123f,.093f,a)+.41f*bell(3.37f,.21f,a);
     P tip=f.tr(radial(k*tw/6,.96f));
     point(tip,sun*.72f*gl,.22f);star(tip,.151f,(sun+white)*1.39f*gl);
   }
 }
 if(a>4.48&&a<12.64){
    float pull=e(5.78,7.31,a),up=e(7.99,9.22,a),far=e(10.82,12.38,a);
    float pitch=-.94f*(1-up)+.18f*cosf(.7*t)*(1-up);float yaw=.27*cosf(t*.73f)*(1-up);
    float angle=-.31f+.041f*t-.29f*up+.84f*far;
    float k=lerp(1.75f,.573f,1-powf(1-pull,2.82f))/(1+6.82f*far);
    float amp=e(4.49,4.97,a)*(1-e(12.21,12.61,a));
    auto atom=[](int i){return radial(tw*i/6,1)+p(0,0,(i%2==0?1:-1)*.1767767f);};
    auto tr=[&](P s){return rz(ry(rx(s-powf(1-pull,2.22f)*atom(0),pitch),yaw),angle)*k+p(-.04f,0,0);};
    auto loc=[&](int i,int j){return p(1.5f*i,1.73205081f*(j+.5f*i),0);};
    auto dst=[&](P c,int i){P o=atom(i);return c+o;};
    auto equip=[&](P center,int i,float yes){
        if(yes<.016f)return;
        P m=center+atom(i),o=tr(m);
        P next=tr(center+atom((i+1)%6));
        P out=tr(m+((i%2==0)?(radial(tw*i/6,1)+p(0,0,-.3535534)):p(0,0,-1.061)));
        P av=uni(next-o),bv=uni(out-o);
        if(simd_length(center)<.01&&i==0){
           float rot=e(5.68,6.88,a),v=.17f*cosf(t*1.2f);
           av=uni(mixc(rx(rz(p(-.79f,-.61f,.0),v),.37f*sinf(1.3*t)),av,rot));
           bv=uni(mixc(rx(rz(p(.79f,-.61f,.0),v),.37f*sinf(1.3*t)),bv,rot));
        }
        float shine=bell(10.11f+i*.114f,.091f,a)*.97f;
        water(o,av,bv,k*yes,shine);
        if(shine>.15f)star(o+p(0,0,.2f*k),.203f*shine,white*shine);
    };
    for(int i=0;i<6;i++){
       float take=i==0?1:e(6.29f+(.099f*i),6.95f+(.126f*i),a);
       equip(p(0,0),i,amp*take);
       if(i!=5)take*=e(6.29f+(.099f*(i+1)),6.95f+(.126f*(i+1)),a);
       if(take<.01)continue;
       P o=tr(atom(i)),q=tr(atom((i+1)%6));
       bonds(o,q,k*take*amp,.12f+.88f*e(6.81f+i*.093f,7.39f+i*.065f,a));
       float rw=e(9.68f+i*.116f,9.93f+i*.116f,a)*amp;
       if(rw>.005){
          P shift=p(0,0,-.033);
          line3(o+shift,q+shift,k*.008f*rw,sun*.71f);
          point(o+shift,sun*.14f*rw,k*.55f);
       }
    }
    if(far>.0001){
      for(int i=-5;i<=5;i++)for(int j=-5;j<=5;j++){
       if((i+2*j)%3||(i==0&&j==0))continue;
       P cc=loc(i,j);
       if(simd_length(cc)>9.f)continue;
       for(int z=0;z<6;z++){
        P x=cc+atom(z),y=cc+atom((z+1)%6);
        float take=e(.156f*simd_length(x)-.088,.156f*simd_length(x)+.077,far)*amp;
        if(take<.014)continue;
        equip(cc,z,take);
        float other=e(.156f*simd_length(y)-.088,.156f*simd_length(y)+.077,far)*amp;
        if(other>.01f)bonds(tr(x),tr(y),k*min(take,other),.4f);
        if((z%2)==0){
           P end=x+radial(tw*z/6,1)+p(0,0,-.3535534);
           if(simd_length(end)<5.71f)bonds(tr(x),tr(end),k*take,.34);
        }
       }
      }
      for(int z=0;z<6;z+=2){
       P src=atom(z);float take=e(.12,.42,far)*amp;
       if(take>.025f)bonds(tr(src),tr(src+radial(tw*z/6,1)+p(0,0,-.3535534)),k*take,.56);
      }
    }
 }
 if(a>12.29){
    float grow=e(14.15f,16.97f,a);
    float fold=1-e(12.8,16.68,a),fly=e(16.68,19,a);
    float size=(.805f+1.53f*fold+.024f*cosf(t*1.3f)+.064f*bell(17.42f,.47f,a))*e(12.32,12.66,a);
    float roll=.63f+.189f*(t-beatTime(13))+.32f*e(15.55,16.76,a);
    Crystal snow{size,.12f*sinf(.76*t)+.24f*fly,-.49f*bell(13.6,1.06,a)+.203f*sinf(2.34f*a)+.76f*bell(17.39,.63,a),roll,t,grow,bell(15.75,.72,a),p(-.036,-.013f+.049f*cosf(t),0)};
    snow.grow();
    float warm=e(12.74,13.58,a)*(1-e(15.95,16.86,a));
    for(int i=0;i<6;i++){
       P target=snow.tr(radial(tw*i/6,.184f+.798f*e(.014,.88,grow)));
       point(target,sun*.59f*warm,.24f);star(target,.15f,(sun+white*.31f)*warm);
       if(warm>.02f)for(int j=0;j<84;j++){
          float seed=h(671*i+j),x=fr(seed+.46f*t),y=1-x;
          float ang=roll+tw*i/6+.94f*(h(728*j+155*i)-.5f);
          P start=radial(ang,1.76f)+p(0,0,1.47f*sinf(47*seed));
          P here=mixc(start,target,x);
          P n=radial(ang+1.57f, .14f*y*sinf(seed*40+10*x+2*t));
          P tint=mixc(aqua,sun,e(.58,1,x))*warm*e(0,.19,x);
          point(here+n,tint,.009f+.022f*h(j+9));
          if(j%5==0)line3(here+n,here+n+.049f*(start-target),.0015,tint*.74f);
       }
    }
    if(fly>.05f){
      for(int i=0;i<4;i++){
        P l=p((i%2==0?-1:1)*(1.83f-.71f*fly),2.19f-2.24f*fly+i*.78f-1.34f,-2.1f+1.08f*h(i));
        Crystal c{.18f+.133f*h(i+2),h(i*84)*2,.36f+t*.3f+i,t*i*.12f,t,1.f,0,l};
        c.sc*=fly;c.grow();
      }
    }
 }
}
