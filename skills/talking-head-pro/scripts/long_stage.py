"""Present the compiled edit. Global frame numbers drive every layer, including the 3D cast."""
import math,functools,bisect,re
from screen import W,H,np,cv2,ivory,gold,ice,ink,snow,overlay,fill,rule,dot,title,paragraph,subtitle,cover,ease,scroll,Plates,clamp,cache
import performer
from blocking import Blocking,enter as plate_time,material_at,readable
def reveal(r,idx,ms):
 t=r['show'][idx];return 0 if t is None else scroll((ms-t+40)/max(80,min(285,(r['stop']-t)*.24)))
def emphasis(r):
 return next((x for x in r['labels'] if 2<=len(x)<=4 and not re.match('^(一|两|那|这|有|所有|终于|事情|地方|时候|上面|大家|家里|办法|今天|后来|时间|其实|问题|结果|东西|样子|开始|真的)',x)),'')
def cue_corner(pic,s):
 if not s:return
 fill(pic,82,73,9,45,gold);title(pic,s,110,95,43,ivory,530,1.,'left',2)
def mention(pic,r,ms,x,y):
 if not r.get('material_start'):return
 show=scroll((ms-r['material_start']+30)/275);word=r.get('match','')
 if not show or len(word)<2:return
 fill(pic,x-5,y+66,round(161*show),8,gold)
 title(pic,word,x-9,y+round(26*(1-show)),97,ivory,880,show,'left',2)
def key(pic,r,ms):
 s=r['headline'] if r.get('focus_time') is not None else ''
 if not s or ms<r['focus_time']:return
 u=scroll((ms-r['focus_time'])/380)
 paragraph(pic,s,118,478+30*(1-u),106,888,gold,u,8,'left')
 fill(pic,125,703,round(370*u),8,ivory)
def series(pic,r,ms,P,carry=False):
 restore=r['graphic']=='restore';words=r['words']
 if not words:return
 n=len(words);w=round((1430-(n-1)*27)/n);h=358
 u=1 if carry else scroll((ms-r['start'])/400)
 h0='再看第 %02d 章'%r['restore']['ch'] if restore else '先记住这组线索'
 title(pic,h0,94,179,67,ivory,1190,u,'left')
 for i,z in enumerate(words):
  x=94+(w+27)*i;k=r['tiles'][i] if i<len(r['tiles']) else None
  v=reveal(r,i,ms);on=max(v,u) if restore else v;top=round(296+33*(1-on))
  line=(gold if v>.2 else (104,110,89))
  fill(pic,x,top,w,h+124,(53,48,33),.60)
  rule(pic,x,top,x+w-2,top,line,6)
  if on:
   if k:overlay(pic,P.tile(k,w,h),x,top+5,(1 if not restore else .47+.53*v)*on)
   else:title(pic,'%02d'%(i+1),x+w//2,top+h//2,140,ice,w-30,on)
   fill(pic,x,top+h,w,124,(27,24,18))
   title(pic,z,x+w//2,top+h+62,73,gold if v>.2 else ivory,w-29,on)
   if v>.2:fill(pic,x,top+h+119,round(w*v),6,gold)
  else:title(pic,str(i+1),x+w//2,top+211,92,(146,154,131),w-11,u)
def relations(pic,r,ms,P):
 op=r['graphic'];words=r['words'];u=scroll((ms-r['start'])/330)
 if op=='parallax':
  x0=758;motion=math.sin(2*math.pi*clamp((ms-r['start']-450)/max(1000,r['stop']-r['start']-760)))
  title(pic,'视差',95,151,77,ice,750,u,'left')
  for y in [337,684]:rule(pic,124,y,1443,y,(114,118,92),3)
  for i,w in enumerate(words):
   z=reveal(r,i,ms);near=w=='近';y=684 if near else 337;x=x0+motion*(386 if near else 115)
   if not z:continue
   col=gold if near else ice;d=126 if near else 80
   rule(pic,758,y-d,758,y+d,(134,120,77),3)
   rule(pic,758,y,x,y,col,9)
   rule(pic,x,y-d*z,x,y+d*z,col,31 if near else 22)
   dot(pic,x,y,22 if near else 17,ivory)
   title(pic,w,210,y-78,73,col,230,z)
  return
 if op=='contrast':
  for j,s in enumerate(words):
   u=reveal(r,j,ms);x=88+737*j
   fill(pic,x,354,675,393,(34,29,18),.90)
   fill(pic,x,354,round(675*u),8,[gold,ice][j])
   if u:paragraph(pic,s,x+337,550+32*(1-u),67,643,[gold,ice][j],u,8)
  return
 if op=='bars':
  vals=[float(re.search('[0-9.]+',w)[0]) for w in words]
  for j,s in enumerate(words):
   u=reveal(r,j,ms);y=300+198*j;v=round(935*vals[j]*u/max(.001,max(vals)))
   fill(pic,145,y-25,v,50,ice if j%2 else gold)
   title(pic,s,195+v,y,77,ivory,376,u,'left')
  return
 n=len(words);centers=np.linspace(304,1276,n);radius=110
 if op=='travel':
  line=scroll((ms-r['start'])/500)
  a,b=centers;rule(pic,a,553,b,553,(107,113,91),6)
  dot(pic,a,553,21,gold);dot(pic,b,553,21,gold,7)
  v=clamp((ms-r['show'][0])/max(380,r['show'][-1]-r['show'][0]))
  if v:rule(pic,a,553,a+(b-a)*v,553,gold,11);dot(pic,a+(b-a)*v,553,25,ivory)
  for j,s in enumerate(words):paragraph(pic,s,centers[j],373,88,526,ivory,reveal(r,j,ms),5)
  return
 for j,s in enumerate(words):
  x=centers[j];v=reveal(r,j,ms)
  if op=='compute':
   if j:
    opchar='＝' if j==2 else ('＋' if re.search('加上|合起来',r['text']) else '－')
    title(pic,opchar,x-(centers[1]-centers[0])/2,488,70,ivory,103,v)
   paragraph(pic,s,x,488+round((1-v)*40),83,405,gold if j==n-1 else ivory,v,8)
   if j==n-1:fill(pic,x-165,658,round(330*v),8,gold)
  else:
   if j<n-1:rule(pic,x,517,centers[j+1],517,(116,118,98),6)
   if j:rule(pic,centers[j-1],517,centers[j-1]+(x-centers[j-1])*v,517,gold,7)
   dot(pic,x,517,21,gold if v else (116,118,98))
   dot(pic,x,517,34,gold if v else (116,118,98),3)
   paragraph(pic,s,x,342 if j%2==0 else 678,81,479,ivory,v,6)
def document(pic,P,r,ms):
 info=r['document'];k=r['asset'];source=P.items[k]
 if not source.get('verified') or source.get('locator')!=info['locator'] or source.get('source')!=info['source']:raise ValueError('画面与原件登记不一致')
 def shorten(v,n):
  v=' '.join(str(v).split());return v if len(v)<=n else v[:n-1]+'…'
 cue_corner(pic,'原件')
 title(pic,shorten(info['source'],21),270,96,49,ivory,1038,1.,'left')
 title(pic,shorten(info['locator'],11),1815,96,45,ice,500,1.,'right')
 words=r['words'];op=info['kind'];box=949 if words else 1690
 frame=P.get(k,r['asset_in']+max(0,ms-r['start']))
 h,w=frame.shape[:2];ratio=min(box/w,681/h)
 thumb=cv2.resize(frame,(max(1,round(w*ratio)),max(1,round(h*ratio))),interpolation=cv2.INTER_AREA if ratio<1 else cv2.INTER_CUBIC)
 fill(pic,100,173,box+12,699,(28,24,20))
 overlay(pic,thumb,106+(box-thumb.shape[1])/2,523-thumb.shape[0]/2)
 if not words:return
 if op=='quote':
  paragraph(pic,words[0],1455,504,66,685,ivory,reveal(r,0,ms),9)
  return
 vals=[float(re.search('[0-9.]+',s)[0]) for s in words] if op=='bars' else []
 for j,s in enumerate(words):
  u=reveal(r,j,ms);y=278+209*j;col=gold if j==len(words)-1 else ivory
  if op=='compute' and j:
   mark='＝' if j==2 else ('＋' if re.search('加上|合起来',r['text']) else '－')
   title(pic,mark,1150,y,71,ice,110,u)
  title(pic,s,1240 if op=='compute' else 1140,y,76,col,570 if op=='compute' else 682,u,'left')
  if vals:fill(pic,1147,y+66,round(633*vals[j]*u/max(.001,max(vals))),20,ice)
  elif op=='compute' and j==1:fill(pic,1135,y+104,round(670*u),5,ice)
@cache(1)
def circle_mask(d):
 alpha=np.zeros((d,d),np.uint8)
 cv2.circle(alpha,(d//2,d//2),d//2-2,255,-1,cv2.LINE_AA)
 return alpha
def actor(pic,P,r,f,t,pose):
 if pose is None:return
 scale,center,y,circle=pose
 if circle>=.9999:
  d=300;x=1565;y=572
  dot(pic,x+d/2,y+d/2,d/2+5,ivory);dot(pic,x+d/2,y+d/2,d/2,(59,52,22))
  actor=performer.draw(f,.284,t,r.get('ask'),True)
  off=(actor.shape[1]-d)//2
  crop=actor[0:d,off:off+d].copy()
  crop[:,:,3]=cv2.min(crop[:,:,3],circle_mask(d))
  overlay(pic,crop,x,y)
  return
 img=performer.draw(f,scale,t,r.get('ask'))
 if circle>0:
  # An iris follows the face into the corner. The shoulder edge never floats above the matte.
  h,w=img.shape[:2];cy=round(528*scale);rad=round(528*scale+455*(1-circle)**3)
  y+=max(0,H+4-y-h)*(1-ease((circle-.13)/.17))
  a=np.zeros((h,w),np.uint8)
  cv2.circle(a,(w//2,cy),rad,255,-1,cv2.LINE_AA)
  img[:,:,3]=cv2.min(img[:,:,3],a)
  if circle>.06:
   disk=pic.copy();dot(disk,center,y+cy,rad+5,ivory);dot(disk,center,y+cy,rad,(59,52,22))
   u=ease((circle-.06)/.22);cv2.addWeighted(pic,1-u,disk,u,0,dst=pic)
 overlay(pic,img,center-img.shape[1]/2,y)
class Film:
 def __init__(self,job,index):
  self.job=job;self.P=Plates(index)
  self.rows=readable(job['shots']);self.starts=[r['first_frame'] for r in self.rows];self.caps=job['captions'];self.times=[v['start'] for v in self.caps]
  self.minfont=999;self.blocking=Blocking(self.rows)
 def frame(self,f,test_frame=None):
  j=bisect.bisect_right(self.starts,f)-1;r=self.rows[j];mode=r['host'];op=r['graphic']
  waiting=f<self.blocking.cuts[j]
  if waiting:mode='full';op='lead'
  elif self.blocking.cuts[j]>self.starts[j]:r=dict(r,start=self.blocking.cuts[j]*40)
  ms=f*40;delta=max(0,ms-r['start']);q=clamp(delta/max(1,r['stop']-r['start']));u=scroll(delta/350)
  k=r['asset'];P=self.P
  at=r['material_start'];enter=plate_time(self.rows[j])
  visible=not waiting and material_at(self.rows[j],ms);elapsed=max(0,ms-enter)
  if op in ('cutaway','chapter','contrast') and visible:
   pic=P.photo(k,r['asset_in']+elapsed,W,H,q)
   if op in ('chapter','contrast'):pic=cv2.addWeighted(pic,.40,P.grid,.60,0)
   else:
    fill(pic,0,0,1920,164,(20,15,9),.31)
    if r['match'] and len(r['match'])>=2 and r['stop']-at>1300:
     fill(pic,75,669,102*len(r['match'])+63,177,ink,.78*scroll(elapsed/300))
     mention(pic,r,ms,102,751)
  elif op in ('series','restore','travel','compute','contrast','instants','bars','parallax','chapter','document'):pic=P.grid.copy()
  elif mode=='wide':pic=P.dim.copy()
  else:pic=P.set.copy()
  if op=='cutaway' and not visible:mode='full'
  if op=='document':
   if not visible:raise ValueError('原件未入画')
   document(pic,P,r,ms)
  elif op=='chapter':
   title(pic,'第 %02d 章'%r['chapter'],960,324,69,ice,1042,u)
   fill(pic,960-round(340*u),410,round(680*u),6,ivory)
   if r['words']:
    v=reveal(r,0,ms);title(pic,r['words'][0],960,579+30*(1-v),171,ivory,1480,v)
  elif op in ('series','restore'):
   prev=self.rows[j-1] if j else {}
   carry=op=='restore' and prev.get('graphic')=='restore' and prev['tiles']==r['tiles'] and prev['words']==r['words']
   series(pic,r,ms,P,carry)
  elif op in ('contrast','travel','instants','bars','compute','parallax'):relations(pic,r,ms,P)
  elif op in ('value','return'):
   word=r['words'][0];v=reveal(r,0,ms)
   if visible:
    overlay(pic,P.photo(k,r['asset_in']+elapsed,913,425,q),115,135,scroll(elapsed/310))
    rule(pic,115,560,1028,560,gold,6)
   y=714 if k else 510
   if op=='return':
    title(pic,'回看第 %02d 章'%r['origin']['chapter'],112,y-93,51,ice,864,v,'left')
   title(pic,word,108,y+round(39*(1-v)),128 if len(word)<8 else 96,gold,930,v,'left')
   if not visible:fill(pic,122,659,round(455*v),9,ivory)
  elif op=='quote':
   v=reveal(r,0,ms)
   title(pic,'“',92,232,196,ice,280,v,'left')
   paragraph(pic,r['words'][0],139,487,81,899,ivory,v,10,'left')
  elif op=='keyline':key(pic,r,ms)
  elif op=='talk' and (r['ask'] or r['id']==self.rows[0]['id'] or j==len(self.rows)-1):
   word=emphasis(r)
   if word and len(word) in (2,3,4):
    v=scroll((ms-(r.get('focus_time') or r['start']))/470)
    if len(word)==2:
     for l,x in enumerate([344,1577]):title(pic,word[l],x,476+44*(1-v),280,gold if not l else ivory,520,v,'center',4)
    else:title(pic,word,331,457+35*(1-v),141,ivory,512,v,'center',3)
  if j==0 and ms<3550 and op!='document':cue_corner(pic,'数字人讲述')
  elif mode!='full' and op not in ('chapter','series','restore','parallax','document'):
   if visible:
    item=P.items[k];cue_corner(pic,'原件' if item.get('verified') else '场景示意' if item['kind']=='still' or item.get('generated') else '实景素材')
   elif r['claim']=='待核实' and re.search('如果|假设|假如',r['text']):cue_corner(pic,'假设')
  actor(pic,P,r,f if test_frame is None else test_frame,delta/1000,self.blocking.frame(f))
  cap=self.caps[bisect.bisect_right(self.times,ms)-1]
  size=subtitle(pic,cap['text'])
  if size:self.minfont=min(self.minfont,size)
  if f>self.job['frames']-13:pic=cv2.convertScaleAbs(pic,alpha=max(0,(self.job['frames']-1-f)/12))
  return pic
