// A textured surface for the presenter. Perspective division, depth buffer and UV interpolation.
// Positions are in portrait pixels, z toward the lens. The rest texture is the pinhole projection.
#include <cmath>
#include <algorithm>
#include <vector>
using namespace std;
struct V {float x,y,d,u,v,lit;};
extern "C" void project(V* m,int rows,int cols,int W,int H,float* uv,float* light,float scale) {
  vector<float> depth(W*H,-1e9f);
  for(int i=0;i<cols*rows;i++){
    V& v=m[i];float q=3000.0f/(3000.0f-v.d);
    v.x=((v.x-561.0f)*q+609.0f)*scale;
    v.y=((v.y-515.0f)*q+563.0f)*scale;
    v.u*=q;v.v*=q; v.d=q;
  }
  auto tri=[&](const V&a,const V&b,const V&c){
    float qx=b.x-a.x,qy=b.y-a.y,rx=c.x-a.x,ry=c.y-a.y;
    float den=qx*ry-qy*rx;
    if(den<1e-7f)return;
    float inv=1/den;
    int x0=max(0,int(ceil(min({a.x,b.x,c.x})-.0001f))),x1=min(W-1,int(max({a.x,b.x,c.x})+.0001f));
    int y0=max(0,int(ceil(min({a.y,b.y,c.y})-.0001f))),y1=min(H-1,int(max({a.y,b.y,c.y})+.0001f));
    for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){
      float dx=x-a.x,dy=y-a.y,j=(dx*ry-dy*rx)*inv,k=(dy*qx-dx*qy)*inv,h=1-j-k;
      if(min({j,h,k})<-.00015f)continue;
      int i=y*W+x;
      float iz=a.d*h+b.d*j+c.d*k;
      if(iz<=depth[i])continue;
      depth[i]=iz;
      uv[2*i]=(a.u*h+b.u*j+c.u*k)/iz;
      uv[2*i+1]=(a.v*h+b.v*j+c.v*k)/iz;
      light[i]=a.lit*h+b.lit*j+c.lit*k;
    }
  };
  for(int y=0;y+1<rows;y++)for(int x=0;x+1<cols;x++){
    int b=y*cols+x;
    tri(m[b],m[b+1],m[b+cols+1]);tri(m[b],m[b+cols+1],m[b+cols]);
  }
}
