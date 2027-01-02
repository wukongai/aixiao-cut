#include <CoreText/CoreText.h>
#include <CoreGraphics/CoreGraphics.h>
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <cmath>
int main(int argc,char**argv){
 if(argc!=5)return 1;
 CFStringRef content=CFStringCreateWithCString(nullptr,argv[1],kCFStringEncodingUTF8);
 CFStringRef family=CFStringCreateWithCString(nullptr,argv[2],kCFStringEncodingUTF8);
 int pts=atoi(argv[3])*3;double stroke=atof(argv[4])*pts;
 CTFontRef font=CTFontCreateWithName(family,pts,nullptr);
 const void* keys[]={kCTFontAttributeName,kCTForegroundColorFromContextAttributeName};
 const void* vals[]={font,kCFBooleanTrue};
 auto attrs=CFDictionaryCreate(nullptr,keys,vals,2,&kCFTypeDictionaryKeyCallBacks,&kCFTypeDictionaryValueCallBacks);
 auto at=CFAttributedStringCreate(nullptr,content,attrs);
 auto line=CTLineCreateWithAttributedString(at);
 CGFloat asc,des,leading;
 double adv=CTLineGetTypographicBounds(line,&asc,&des,&leading);
 int pad=pts/3;int w=(ceil((adv+2*pad)/3))*3,h=(ceil((asc+des+2*pad)/3))*3;
 auto cs=CGColorSpaceCreateDeviceGray();
 std::vector<unsigned char> buffer(w*h);
 auto ctx=CGBitmapContextCreate(buffer.data(),w,h,8,w,cs,kCGImageAlphaNone);
 CGContextSetShouldAntialias(ctx,true);
 CGContextSetShouldSmoothFonts(ctx,false);
 CGContextSetGrayFillColor(ctx,1.,1.);
 CGContextSetGrayStrokeColor(ctx,1.,1.);
 CGContextSetTextPosition(ctx,pad,des+pad);
 CGContextSetLineWidth(ctx,stroke);
 CGContextSetLineJoin(ctx,kCGLineJoinRound);
 CGContextSetTextDrawingMode(ctx,stroke>0?kCGTextFillStroke:kCGTextFill);
 CTLineDraw(line,ctx);
 printf("P5\n%d %d\n255\n",w,h);fwrite(buffer.data(),1,w*h,stdout);
 return 0;
}
