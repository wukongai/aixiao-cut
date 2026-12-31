
#include <metal_stdlib>
using namespace metal;
struct U{float4 t;float4 e;float4 r;float4 s;};
struct V{float4 p;float4 c;float4 n;};
struct F{float4 p [[position]]; float2 uv;};
struct FT{float4 p [[position]];float4 c;float4 n;float3 world;float size [[point_size]];};
constexpr sampler S(coord::normalized,address::clamp_to_edge,filter::linear);
vertex F screen(uint i[[vertex_id]]){
 float2 uv=float2((i<<1)&2,i&2);
 return F{float4(uv*float2(2,-2)+float2(-1,1),.9999,1),uv};
}
float hash(float2 p){
 float3 q=fract(float3(p.xyx)*float3(.1031,.1030,.0973));
 q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);
}
float noise(float2 p){
 float2 i=floor(p),f=fract(p); f=f*f*(3.-2.*f);
 return mix(mix(hash(i),hash(i+float2(1,0)),f.x),mix(hash(i+float2(0,1)),hash(i+1),f.x),f.y);
}
float fb(float2 p,int n=6){
 float f=0.,a=.521;
 for(int i=0;i<n;i++){f+=a*noise(p);p=float2(p.x*1.61+p.y*1.29,p.y*1.61-p.x*1.29)+float2(4.52,7.74);a*=.49;}
 return f;
}
float3 stars(float2 uv,float sc,float strength,float t){
 float2 i=floor(uv*sc), d=fract(uv*sc)-.5;
 float id=hash(i);
 d+=.68*(float2(hash(i+13.),hash(i+7.))-.5);
 float r2=dot(d,d);
 float a=(.52+.48*cos(t*.9+id*543.))*smoothstep(.67,1.,id);
 return strength*a*(exp(-r2*sc*16)+.05*exp(-r2*sc*1.4))*mix(float3(.24,.58,1.),float3(1.,.78,.53),hash(i+32.17));
}
fragment float4 bg(F b[[stage_in]], constant U& u[[buffer(0)]]){
 float t=u.t.x, ice=u.t.y, water=u.t.z, cold=u.t.w;
 float2 p=(u.s.w>.5?(b.uv-float2(.30,.5))*float2(3.5555556,-2):(b.uv-.5)*float2(2,-3.5555556));
 float2 uv=(p+float2(.023*t,.08*sin(t*.35)))*(1.-.035*cos(t*.62));
 float3 c=float3(.001,.002,.008);
 if(ice<.5&&water<1.){
   float2 q=uv; q.x-=.021*t;
   float2 x=float2(.78*q.x+.61*q.y,.78*q.y-.61*q.x);
   x.y-=.12-.3*sin(t*.38);
   x.x+=.14*t*.13;
   float rr=x.y+.48*(fb(x*.94)-.5);
   float n=fb(x*2.7+fb(x*4.2,4)*.76,8);
   float m=fb(x*4.5+float2(n,.35)*4.,7);
   float h=exp(-abs(rr)*3.4)*pow(saturate(n*1.41-.1),2.5);
   float3 pink=mix(float3(.24,.09,.64),float3(.99,.295,.078),smoothstep(.3,.76,m+.08*x.y));
   c+=h*mix(pink,float3(.05,.42,1.),smoothstep(.22,.67,x.x*.4+.46-.48*n))*(.38+m*.49);
   c+=float3(.57,.14,.29)*exp(-6.*abs(rr))*.56*pow(m,2.);
   c+=float3(.10,.08,.32)*pow(fb(x*1.64+7.,6),4.);
   c*=.18+.9*smoothstep(.23,.7,fb(x*3.45+n*2.,7));
   c+=float3(.004,.012,.045)*(.4+.35*p.y);
   c+=stars(uv,28.,1.52,t)+stars(uv,80.,1.4,t)+stars(uv*1.12,155.,2.5,t)*(.21+h*4.2);
 }
 if(ice>.5||water>0.){
   float2 src=float2(-.4+.22*sin(.5*t),1.99);
   float2 r=p-src;
   float a=atan2(r.x,-r.y);
   float z=exp(-length(r)*1.47);
   float beam=pow(fb(float2(a*7.+t*.16,.13*t),6),2.);
   float f=fb(uv*.82+.22*fb(uv*1.3),5);
   float3 sea=float3(.0001,.004,.014)+float3(.002,.38,.61)*(.34+f)*z*(1.+beam*6.);
   sea+=float3(.0,.27,.35)*smoothstep(.2,1.5,p.y)*pow(fb(float2(1.*uv.x,13.*uv.y)+float2(.25*t,-.08*t),6),5.);
   sea+=float3(.001,.061,.107)*exp(-.8*length(p))*(beam+.34);
   if(ice>.5){
     sea*=float3(.49,.40,.82);
     sea+=float3(.008,.045,.123)*exp(-2.17*abs(.21+p.x*.4+p.y))*(.31+f*.82);
     sea+=float3(.26,.1,.023)*pow(saturate(1.-length(p-float2(1.1,.99))/2.5),3.)*(beam+f);
     sea*=1.-cold*.69;
   }
   c=mix(c,sea,saturate(water+ice));
 }
 float wave=u.e.w;
 c*=1.-u.e.x*.9;
 c+=float3(.06,.34,.75)*wave*exp(-length(p-float2(0,.12))*1.64);
 return float4(c,1.);
}
vertex FT vert(device const V* list[[buffer(0)]],constant U& u[[buffer(1)]],uint i[[vertex_id]]){
 V v=list[i];
 float w=1.-v.p.z/3.7;
 FT o;
 float2 p=v.p.xy;
 bool wide=u.s.w>.5;
 o.p=wide ? float4(.39*p.x-.395*w,.693333*p.y+.048*w,w-.035,w) : float4(p.x,(p.y+.15*w)*.5625,w-.035,w);
 o.world=v.p.xyz;o.n=v.n;o.c=v.c;o.size=clamp(v.p.w*(wide?374.:540.)/max(.05,w),1.,480.);
 return o;
}
fragment float4 pt(FT f[[stage_in]],float2 xy[[point_coord]]){
 float2 r=xy*2.-1.;
 float l=dot(r,r);
 if(l>1.)discard_fragment();
 float v;
 if(f.n.w<1.) v=exp(-l*6.1)*.64+exp(-l*12.)*.65;
 else if(f.n.w<2.)v=(.33+smoothstep(.58,.88,l)*.32)*(1.-smoothstep(.72,1.,l));
 else if(f.n.w<3.)v=exp(-l*6.)*.35+exp(-l*150.)+.44*(exp(-abs(r.x)*115.-abs(r.y)*4.)+exp(-abs(r.y)*170.-abs(r.x)*3.));
 else v=1.-smoothstep(.53,1.,l);
 return float4(f.c.rgb*v,f.c.a);
}
fragment float4 frag(FT f[[stage_in]],constant U& u[[buffer(0)]]){
 if(f.n.w<.5)return f.c;
 float3 dir=normalize(float3(0.,0.,3.7)-f.world);
 float3 N=normalize(f.n.xyz);
 N=dot(N,dir)<0.?-N:N;
 float3 R=reflect(-dir,N);
 float nv=max(0.,dot(N,dir));
 float fres=pow(1.-nv,3.);
 float3 L=normalize(float3(-.73,.86,.71));
 float3 light=float3(1.,.89,.75);
 float3 north=float3(.44,.92,1.);
 float spec=pow(saturate(dot(L,R)),34.)+1.4*pow(saturate(dot(R,normalize(float3(.65,.55,-.5)))),36.);
 if(f.n.w<1.5){
    float3 base=f.c.rgb*(.092+.78*pow(saturate(dot(N,L)),.8)+.42*pow(saturate(-N.y),3.));
    float d=max(0.,dot(R,-L));
    base+=north*(.16+.65*d)*fres+.8*fres*f.c.rgb+light*2.4*spec;
    base+=smoothstep(.91,.99,R.y)*north*.46;
    base+=float3(1.,.48,.21)*pow(saturate(dot(R,normalize(float3(-.65,-.52,-.38)))),18.);
    return float4(base,f.c.w);
 }
 if(f.n.w<2.5){
    float glint=smoothstep(.68,.85,cos(dot(R,float3(2.2,4.5,.6))+2.*u.t.x));
    float bright=dot(N,L);
    float k=smoothstep(-.12,.53,bright);
    float3 env=mix(float3(.015,.12,.265),float3(.57,.92,1.1),k);
    float3 color=mix(f.c.rgb,env,.64)*(.55+.56*glint)+north*(.11+.93*fres);
    color+=spec*1.2*light+float3(1.0,.6,.22)*pow(saturate(dot(R,normalize(float3(1.,.24,.23)))),12.);
    color*=.31+.28*fb(f.world.xy*48.,4);color*=float3(.74,.94,1.15)*(.64+.62*smoothstep(-.3,.96,bright));color+=spec*.66*light;
    return float4(color,f.c.w);
 }
 return f.c;
}
fragment float4 grade(F b[[stage_in]],constant U& u[[buffer(0)]],
 texture2d<half> img[[texture(0)]],texture2d<half> blur[[texture(1)]],texture2d<half> bloom[[texture(2)]],
 texture2d<half> title[[texture(3)]]){
 float2 uv=b.uv;
 float2 p=(uv-.5)*float2(2.,3.55);
 float t=u.t.x;
 float a=hash(b.p.xy+fract(t)*14.);
 float2 sk=(uv-.5)*.0021;
 float3 v=float3(img.sample(S,uv).xyz);
 v.r=img.sample(S,uv+sk).x;v.b=img.sample(S,uv-sk).z;
 v+=float3(blur.sample(S,uv).xyz)*.31+float3(bloom.sample(S,uv).xyz)*.40;
 v+=u.r.x*float3(.73,.87,1.)*max(.03,exp(-1.89*length(p+.14)));
 v*=1.-.54*smoothstep(.4,1.96,length(p));
 if(u.s.w>.5)v*=1.-.78*smoothstep(.45,.6,uv.x);
 else v*=1.-.75*smoothstep(.649,.754,uv.y);
 v*=1.-.34*exp(-52.*(uv.y-.18)*(uv.y-.18));
 v=pow(max(float3(0),v*1.1/(.92+v*1.1)),float3(.50));
 v=clamp((v-.046)*1.11,.0,1.)+(a-.5)*.021;
 if(u.r.y>=0.)v=mix(v,u.r.yzw,.72*(1.-smoothstep(.06,.45,max(max(v.r,v.g),v.b))));
 if(u.s.x>=0.){
   float light=max(max(v.r,v.g),v.b);
   v=mix(v,u.s.xyz*light,0.7*smoothstep(.13,.63,light)*(1.-smoothstep(.8,1.,min(min(v.r,v.g),v.b))));
 }
 float4 text=float4(title.sample(S,uv));
 return float4(text.rgb+v*(1.-text.a),1.);
}
