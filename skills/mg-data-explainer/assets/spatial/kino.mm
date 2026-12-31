
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#import <MetalPerformanceShaders/MetalPerformanceShaders.h>
#import <CoreText/CoreText.h>
#import <CoreGraphics/CoreGraphics.h>
#import <simd/simd.h>
#include <algorithm>
#include <vector>
#include <string>
#include <cmath>
#include <fstream>
#include <array>
using namespace std;
using P=simd_float3; using Q=simd_float4; using F2=simd_float2;
constexpr float PI_=3.14159265359f, tw=2*PI_;
int W=1080,H=1920;
bool wideFrame=false;
inline P p(float a,float b,float c=0){return P{a,b,c};}
inline P gray(float s){return p(s,s,s);}
inline Q q(P v,float a=1){return Q{v.x,v.y,v.z,a};}
inline float sat(float x){return max(0.f,min(x,1.f));}
inline float e(float a,float b,float x){float f=sat((x-a)/(b-a));return f*f*(3-2*f);}
inline float bell(float a,float w,float x){x=(x-a)/w;return expf(-x*x);}
inline float lerp(float a,float b,float d){return a+(b-a)*d;}
inline P mixc(P a,P b,float d){return a*(1-d)+b*d;}
inline P rx(P a,float t){return p(a.x,a.y*cosf(t)-a.z*sinf(t),a.z*cosf(t)+a.y*sinf(t));}
inline P ry(P a,float t){return p(a.x*cosf(t)+a.z*sinf(t),a.y,a.z*cosf(t)-a.x*sinf(t));}
inline P rz(P a,float t){return p(a.x*cosf(t)-a.y*sinf(t),a.y*cosf(t)+a.x*sinf(t),a.z);}
inline P radial(float t,float r){return p(cosf(t)*r,sinf(t)*r);}
inline P uni(P a){return a*simd_rsqrt(max(1e-17f,simd_dot(a,a)));}
inline float h(unsigned i){i=(i^61u)^(i>>16u);i*=9u;i^=i>>4u;i*=0x27d4eb2du;i^=i>>15u;return (i>>8)/16777216.f;}
inline float fr(float x){return x-floorf(x);}
P frost=p(.16,.72,1.29),aqua=p(.12,1.34,1.58),sun=p(1.76,.626,.14),rose=p(1.90,.146,.31),orchid=p(.43,.17,1.48),white=p(1.32,1.39,1.41);
struct V{Q p,c,n;};
struct U{Q t,e,r,s;} u;
vector<V> opaque,film,points;
int kind=0;
float timeS=0,phase=0,marks[101],total;
int nmark=0,idx=0;
float beats[101];
NSArray *headings,*looks;
NSDictionary *look;
float beatTime(float n){
 for(int i=0;i<nmark;i++)
   if(n<=beats[i+1])return lerp(marks[i],marks[i+1],sat((n-beats[i])/(beats[i+1]-beats[i])));
 return total;
}
P colorFrom(NSString *key,P fallback){
 NSArray *v=look[key];
 return v.count==3?p([v[0] floatValue],[v[1] floatValue],[v[2] floatValue]):fallback;
}

NSArray *lines;
int lim[4]={W,H,0,0};
inline void point(P s,P c,float d,int m=0){
 if(s.z>3.53f||d<.00008f)return;
 float f=1-s.z/3.7f;
 if(fabsf(s.x)>1.06f*f+d||fabsf(s.y)>1.97f*f+d)return;
 float b=sat(d*540/f); c*=b*b;
 points.push_back({q(s,d),q(c),Q{0,0,0,float(m)}});
}
inline void face(vector<V>&v,P a,P b,P c,P col,P n,float mt=0){
 Q cc=q(col),nn=q(n,mt);
 v.push_back({q(a),cc,nn});v.push_back({q(b),cc,nn});v.push_back({q(c),cc,nn});
}
inline void quad(vector<V>&v,P a,P b,P c,P d,P col,P n,float mt=0){
 face(v,a,b,c,col,n,mt);face(v,c,d,a,col,n,mt);
}
inline void line3(P a,P b,float w,P col){
 P dd=uni(simd_cross(b-a,p(0,0,3.7)-a))*w*.5f;
 quad(film,a-dd,a+dd,b+dd,b-dd,col,p(0,0,1));
}
inline void star(P a,float r,P col){point(a,col,r,2);point(a,col*.188f,r*2.17f);}
inline void dust(float t,float density,float flight,float strength,float gold){
 for(int i=1;i<density;i++){
  float r=h(i),s=h(i+5491),o=h(i+73047),f=h(i+7017);
  float z=fr(o+flight+.006f*t)*7.6f-4.17f;
  float x=(r-.5f)*3.82f+.05f*cosf(t+o*17),y=(s-.5f)*5+.08f*sinf(t*.6f+r*23);
  float d=.003f+.018f*f*f*f*f,blur=e(1.4,3.4,z);
  float a=(.023f+.58f*r*r)*(.6f+.4f*cosf(f*897+1.6f*t))*strength*(1-e(2.61,3.41,z))*e(-4.2,-3.66,z);
  P clr=mixc(frost,sun,gold*h(i+656)*h(i+24))*a;
  point(p(x,y,z),clr*(1-.82f*blur),d*(1+4*blur),blur>.36f?1:0);
  if(i%71==7)star(p(x,y,z),d*8,clr*2);
  if(i%217==3)point(p(x,y,z),clr*.3f,d*15,1);
 }
}
void makeAI();
void makeIce();
#include "jelly.hpp"
#include "snow.hpp"
id<MTLDevice> dev;
id<MTLCommandQueue> que;
id<MTLLibrary> lib;
id<MTLRenderPipelineState> back,flat,glow,dots,finish;
id<MTLTexture> ms,rgb,zbuf,small,medium,big,hud,finalTex;
id<MTLDepthStencilState> depth,layer;
MPSImageGaussianBlur *soft,*halo;
MPSImageBilinearScale *rescale;
id<MTLBuffer> mem;
NSData *none;
vector<uint8_t> pixels(W*H*4),textPixels(W*H*4);
id<MTLTexture> tex(int w,int h,MTLPixelFormat fmt,bool cpu=false){
 auto d=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:fmt width:w height:h mipmapped:NO];
 d.storageMode=cpu?MTLStorageModeShared:MTLStorageModePrivate;
 d.usage=fmt==MTLPixelFormatDepth32Float?MTLTextureUsageRenderTarget:MTLTextureUsageShaderRead|MTLTextureUsageShaderWrite|MTLTextureUsageRenderTarget;
 return [dev newTextureWithDescriptor:d];
}
id<MTLRenderPipelineState> pipe(NSString *v,NSString *f,bool add=false,bool end=false){
 auto d=[MTLRenderPipelineDescriptor new];d.vertexFunction=[lib newFunctionWithName:v];d.fragmentFunction=[lib newFunctionWithName:f];
 d.colorAttachments[0].pixelFormat=end?MTLPixelFormatBGRA8Unorm:MTLPixelFormatRGBA16Float;
 if(!end){d.depthAttachmentPixelFormat=MTLPixelFormatDepth32Float;d.rasterSampleCount=4;}
 if(add){
 d.colorAttachments[0].blendingEnabled=YES;
 d.colorAttachments[0].sourceRGBBlendFactor=MTLBlendFactorOne;d.colorAttachments[0].destinationRGBBlendFactor=MTLBlendFactorOne;
 }
 NSError *err=nil;auto state=[dev newRenderPipelineStateWithDescriptor:d error:&err];
 if(!state){NSLog(@"%@",err);exit(2);}
 return state;
}
void init(){
 dev=MTLCreateSystemDefaultDevice();if(!dev){fprintf(stderr,"no Metal device\n");exit(2);}
 que=[dev newCommandQueue];
 NSError *err=nil;
 NSString *source=[NSString stringWithContentsOfFile:@"prism.metal" encoding:NSUTF8StringEncoding error:&err];
 lib=[dev newLibraryWithSource:source options:nil error:&err];if(!lib){NSLog(@"%@",err);exit(2);}
 back=pipe(@"screen",@"bg");flat=pipe(@"vert",@"frag");glow=pipe(@"vert",@"frag",true);dots=pipe(@"vert",@"pt",true);
 finish=pipe(@"screen",@"grade",false,true);
 auto d=[MTLDepthStencilDescriptor new];d.depthCompareFunction=MTLCompareFunctionLessEqual;d.depthWriteEnabled=true;
 depth=[dev newDepthStencilStateWithDescriptor:d];d.depthWriteEnabled=false;layer=[dev newDepthStencilStateWithDescriptor:d];
 rgb=tex(W,H,MTLPixelFormatRGBA16Float);
 auto desc=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatRGBA16Float width:W height:H mipmapped:NO];
 desc.textureType=MTLTextureType2DMultisample;desc.sampleCount=4;desc.usage=MTLTextureUsageRenderTarget;desc.storageMode=MTLStorageModePrivate;
 ms=[dev newTextureWithDescriptor:desc];desc.pixelFormat=MTLPixelFormatDepth32Float;zbuf=[dev newTextureWithDescriptor:desc];
 small=tex(W/3,H/3,MTLPixelFormatRGBA16Float);medium=tex(W/3,H/3,MTLPixelFormatRGBA16Float);big=tex(W/3,H/3,MTLPixelFormatRGBA16Float);
 hud=tex(W,H,MTLPixelFormatBGRA8Unorm,true);finalTex=tex(W,H,MTLPixelFormatBGRA8Unorm,true);
 mem=[dev newBufferWithLength:128*1024*1024 options:MTLResourceStorageModeShared];
 rescale=[[MPSImageBilinearScale alloc] initWithDevice:dev];
 soft=[[MPSImageGaussianBlur alloc]initWithDevice:dev sigma:2.6];
 halo=[[MPSImageGaussianBlur alloc]initWithDevice:dev sigma:14];
}
CGContextRef cx;
void label(NSString *s,float x,float y,float size,float maxw,NSString *font,P color,float a,float spacing=1.1f){
 if(a<.01||s.length==0)return;
 CTFontRef f=CTFontCreateWithName((__bridge CFStringRef)font,size,NULL);
 NSDictionary *attr=@{(__bridge NSString*)kCTFontAttributeName:(__bridge id)f,(__bridge NSString*)kCTKernAttributeName:@(spacing),(__bridge NSString*)kCTForegroundColorFromContextAttributeName:@YES};
 auto st=[[NSAttributedString alloc]initWithString:s attributes:attr];
 CTLineRef l=CTLineCreateWithAttributedString((__bridge CFAttributedStringRef)st);
 CGRect bb=CTLineGetBoundsWithOptions(l,kCTLineBoundsUseGlyphPathBounds);
 if(bb.size.width>maxw+.3f){CFRelease(l);CFRelease(f);label(s,x,y,size*(maxw-4.)/bb.size.width,maxw,font,color,a,spacing*.94f);return;}
 float left=x-bb.size.width*.5,top=y-bb.size.height*.5;
 lim[0]=min(lim[0],int(left));lim[1]=min(lim[1],int(top));lim[2]=max(lim[2],int(ceil(left+bb.size.width)));lim[3]=max(lim[3],int(ceil(top+bb.size.height)));
 if(lim[0]<W*.055f||lim[1]<H*.15f||lim[2]>W*.85f||lim[3]>H*.78f){NSLog(@"文字越界 %@",s);exit(5);}
 CGContextSetRGBFillColor(cx,color.x,color.y,color.z,sat(a));
 CGContextSetTextPosition(cx,left-bb.origin.x,H-y-CGRectGetMidY(bb));CTLineDraw(l,cx);CFRelease(l);CFRelease(f);
}
#include "type.hpp"
void captions(){
 auto cs=CGColorSpaceCreateDeviceRGB();
 memset(textPixels.data(),0,textPixels.size());cx=CGBitmapContextCreate(textPixels.data(),W,H,8,4*W,cs,kCGImageAlphaPremultipliedFirst|kCGBitmapByteOrder32Little);
 CGColorSpaceRelease(cs);
 auto shadow=CGColorCreateGenericRGB(0,0,0,.98);
 CGContextSetShadowWithColor(cx,CGSizeMake(0,-3),8,shadow);
 CGContextSetShouldAntialias(cx,true);
 typography();
 CGContextRelease(cx);CGColorRelease(shadow);
 [hud replaceRegion:MTLRegionMake2D(0,0,W,H) mipmapLevel:0 withBytes:textPixels.data() bytesPerRow:W*4];
}
void frame(float t){
 timeS=t;idx=0;while(idx+1<nmark&&marks[idx+1]<=t)++idx;
 look=looks[idx];
 float rate=[look[@"speed"] floatValue];
 float part=sat((t-marks[idx])/(marks[idx+1]-marks[idx]));
 if(rate!=1){
   part=1.f-powf(1.f-part,rate);timeS=lerp(marks[idx],marks[idx+1],part);
 }
 phase=lerp(beats[idx],beats[idx+1],part);
 opaque.clear();film.clear();points.clear();
 u={Q{timeS,float(kind),0,0},Q{},q(colorFrom(@"bg",gray(-1)),0),q(colorFrom(@"accent",gray(-1)),float(wideFrame))};
 u.r=Q{0,u.r.x,u.r.y,u.r.z};
 if(kind)makeIce();else makeAI();captions();
 id<MTLCommandBuffer> batch=[que commandBuffer];
 auto rp=[MTLRenderPassDescriptor renderPassDescriptor];rp.colorAttachments[0].texture=ms;rp.colorAttachments[0].resolveTexture=rgb;
 rp.colorAttachments[0].loadAction=MTLLoadActionDontCare;rp.colorAttachments[0].storeAction=MTLStoreActionMultisampleResolve;
 rp.depthAttachment.texture=zbuf;rp.depthAttachment.loadAction=MTLLoadActionClear;rp.depthAttachment.clearDepth=1;
 rp.depthAttachment.storeAction=MTLStoreActionDontCare;
 id<MTLRenderCommandEncoder> enc=[batch renderCommandEncoderWithDescriptor:rp];
 [enc setRenderPipelineState:back];[enc setFragmentBytes:&u length:sizeof(U) atIndex:0];[enc drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:3];
 [enc setVertexBytes:&u length:sizeof(U) atIndex:1];size_t offset=0;
 auto draw=[&](vector<V>&list,id<MTLRenderPipelineState> ps, bool dot,bool solid){
   if(list.empty())return;
   size_t nb=list.size()*sizeof(V);if(offset+nb>mem.length){fprintf(stderr,"geometry budget\n");exit(7);}
   memcpy((uint8_t*)mem.contents+offset,list.data(),nb);[enc setVertexBuffer:mem offset:offset atIndex:0];
   [enc setRenderPipelineState:ps];[enc setDepthStencilState:solid?depth:layer];
   [enc drawPrimitives:(dot?MTLPrimitiveTypePoint:MTLPrimitiveTypeTriangle) vertexStart:0 vertexCount:list.size()];
   offset=(offset+nb+255)&~255;
 };
 draw(opaque,flat,false,true);draw(film,glow,false,false);draw(points,dots,true,false);[enc endEncoding];
 [rescale encodeToCommandBuffer:batch sourceTexture:rgb destinationTexture:small];
 [soft encodeToCommandBuffer:batch sourceTexture:small destinationTexture:medium];
 [halo encodeToCommandBuffer:batch sourceTexture:medium destinationTexture:big];
 auto fp=[MTLRenderPassDescriptor renderPassDescriptor];fp.colorAttachments[0].texture=finalTex;fp.colorAttachments[0].storeAction=MTLStoreActionStore;
 enc=[batch renderCommandEncoderWithDescriptor:fp];[enc setRenderPipelineState:finish];
 [enc setFragmentBytes:&u length:sizeof(U) atIndex:0];[enc setFragmentTexture:rgb atIndex:0];[enc setFragmentTexture:medium atIndex:1];
 [enc setFragmentTexture:big atIndex:2];[enc setFragmentTexture:hud atIndex:3];
 [enc drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:3];[enc endEncoding];[batch commit];[batch waitUntilCompleted];
 if(batch.error){NSLog(@"%@",batch.error);exit(8);}
 [finalTex getBytes:pixels.data() bytesPerRow:W*4 fromRegion:MTLRegionMake2D(0,0,W,H) mipmapLevel:0];
 if(fwrite(pixels.data(),1,pixels.size(),stdout)!=pixels.size())exit(9);
}
int main(int argc, const char **argv){@autoreleasepool{
 if(argc<2)return 2;
 NSString *source=@(argv[1]);
 NSData *d=[NSData dataWithContentsOfFile:source];if(!d)return 4;
 NSDictionary *data=[NSJSONSerialization JSONObjectWithData:d options:0 error:nil];
 lines=data[@"cues"];nmark=int(lines.count);total=[data[@"duration"] floatValue];
 if(nmark<1||nmark>99||!(total>0))return 6;
 kind=[data[@"motion"] isEqualToString:@"lattice"]?1:0;
 headings=data[@"headings"];looks=data[@"looks"];
 if(looks.count!=nmark||[data[@"beats"] count]!=nmark+1)return 6;
 if([data[@"wide"] boolValue]){wideFrame=true;W=1920;H=1080;lim[0]=W;lim[1]=H;}
 for(int j=0;j<=nmark;j++)beats[j]=[data[@"beats"][j] floatValue];
 for(int j=0;j<nmark;j++)marks[j]=[lines[j][@"start"] floatValue];marks[nmark]=total;
 init();
 int count=[data[@"frames"] intValue];
 for(int j=0;j<(argc>2?argc-2:count);j++){@autoreleasepool{
   float frameT=j/30.f;
   if(argc>2){float k=atof(argv[2+j]);if(k<0||k>=total)return 10;frameT=k;}
   frame(frameT);
   if(j%120==0||argc>2)fprintf(stderr,"%d/%d  %.2f  beat %.2f  %zu vtx, %zu particles\n",j,count,frameT,phase,opaque.size()+film.size(),points.size());
 }}
 fprintf(stderr,"limits %d %d %d %d\n",lim[0],lim[1],lim[2],lim[3]);
}return 0;}
