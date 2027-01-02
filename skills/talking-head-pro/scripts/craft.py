"""Produce original silent 3D product inserts from a surface of revolution. No external assets."""
import math,json,sys,subprocess as sp,argparse
from pathlib import Path
from source import save,read,sha,probe,fingerprint
# Height in local object space, radius, material. Mesh resolution is independent of frame size.
FORMS={
 'trophy':dict(terms=['奖杯','捧杯','冠军奖杯','夺冠','颁奖'],shape=[(-1,.46),(-.94,.46),(-.91,.42),(-.68,.38),(-.66,.34),(-.61,.34),(-.59,.25),(-.50,.24),(-.47,.14),(-.42,.12),(-.15,.08),(-.10,.16),(-.05,.16),(.02,.22),(.10,.36),(.22,.46),(.44,.52),(.59,.53),(.77,.54),(.81,.59),(.85,.59),(.87,.48),(.80,.47),(.35,.38),(.18,.0)]),
 'vessel':dict(terms=['陶器','花瓶','陶土','陶瓷','拉坯','瓶身','陶罐'],shape=[(-1,.32),(-.97,.38),(-.89,.40),(-.61,.52),(-.32,.64),(-.03,.70),(.19,.69),(.41,.61),(.54,.42),(.64,.28),(.83,.26),(.90,.32),(.94,.32),(.95,.24),(.66,.21)]),
 'pawn':dict(terms=['棋子','国际象棋','棋盘'],shape=[(-1,.47),(-.90,.49),(-.82,.39),(-.76,.39),(-.68,.31),(-.55,.26),(-.24,.19),(.08,.18),(.10,.34),(.18,.32),(.20,.17),(.27,.21),(.32,.30),(.54,.38),(.72,.34),(.86,.22),(.93,.06),(.94,0.)])}
def requests(doc):
    from scout import subjects
    t=''.join(subjects(r['text']) for r in doc['beats'] if r.get('request')!='证据待核')
    return [name for name,c in FORMS.items() if any(q in t for q in c['terms'])]
def solid(form,output,n=160):
    import numpy as np,cv2
    cv2.setNumThreads(1)
    d=FORMS[form];resolution=48;paths=[]
    a=np.linspace(0,2*math.pi,resolution+1)
    profile=np.array(d['shape'])
    paths.append((np.array([np.stack([np.cos(a)*r,a*0+y,np.sin(a)*r],axis=1) for y,r in profile]),True))
    if form=='trophy':
        for sign in (-1,1):
            b=np.linspace(0,1,26)
            # Handle tubes follow two cubic arcs, with transported circular sections.
            control=np.array([[.45,.64],[1.24,.97],[.75,.09],[.31,.10]])
            curve=np.array([(1-b)**3,3*b*(1-b)**2,3*b**2*(1-b),b**3]).T@control
            tangent=np.gradient(curve,axis=0);norm=tangent[:,::-1]*[1,-1];norm/=np.linalg.norm(norm,axis=1,keepdims=True)
            c=np.linspace(0,2*math.pi,11);paths.append((np.stack([np.stack([(q[0]+z[0]*.049*np.cos(c))*sign,q[1]+z[1]*.049*np.cos(c),.049*np.sin(c)],axis=1) for q,z in zip(curve,norm)]),False))
    faces=[]
    for data,main in paths:
        f=np.stack((data[:-1,:-1],data[:-1,1:],data[1:,1:],data[1:,:-1]),axis=2).reshape(-1,4,3)
        faces.append(f)
    g=np.concatenate(faces)
    yy,xx=np.mgrid[:720,:1280];vign=np.exp(-((xx-640)/500)**2-((yy-330)/360)**2)
    bg=(np.array([24,16,8])+vign[:,:,None]*[58,50,9]).astype('uint8')
    for i in range(15,1280,80):cv2.line(bg,(i,0),(i,719),(33,30,16),1)
    for i in range(15,720,80):cv2.line(bg,(0,i),(1279,i),(33,30,16),1)
    light=np.array([-.64,.66,.38]);light/=np.linalg.norm(light);eye=np.array([0,0,1.])
    albedo=np.array([59,176,252] if form=='trophy' else [216,173,87] if form=='vessel' else [215,235,240])
    cmd=['ffmpeg','-v','error','-n','-f','rawvideo','-pix_fmt','bgr24','-s','1280x720','-r','25','-i','-','-an','-pix_fmt','yuv420p','-c:v','libx264','-threads','2','-preset','veryfast','-crf','14','-movflags','+faststart',str(output)]
    proc=sp.Popen(cmd,stdin=sp.PIPE)
    try:
        for t in range(n):
            u=t/n;angle=.88*math.sin(2*math.pi*u-.95);a=math.cos(angle);b=math.sin(angle)
            tip=.14+.08*math.cos(2*math.pi*u);k=math.cos(tip);l=math.sin(tip)
            p=g@np.array([[a,0,-b],[0,1,0],[b,0,a]])@np.array([[1,0,0],[0,k,l],[0,-l,k]])
            mid=p.mean(axis=1);z=mid[:,2];normal=np.cross(p[:,1]-p[:,0],p[:,3]-p[:,0]);normal/=np.maximum(np.linalg.norm(normal,axis=1,keepdims=True),1e-8)
            normal*=np.where(normal[:,2:3]<0,-1,1);shade=.27+.66*np.clip(normal@light,0,1)
            spec=np.clip(normal@((light+eye)/np.linalg.norm(light+eye)),0,1)**48
            rim=(1-normal[:,2])**3
            gloss=(np.cos(normal[:,0]*12+normal[:,1]*4-.7+u*.8)*.5+.5)**6
            color=albedo*shade[:,None]+spec[:,None]*[245,226,206]+rim[:,None]*[84,116,118]+gloss[:,None]*[58,72,58]
            if form=='trophy':color[mid[:,1]<-.68]=color[mid[:,1]<-.68]*[.40,.22,.13]+[26,19,8]
            color=np.clip(color,0,255).astype('uint8')
            zoom=1160+68*math.cos(2*math.pi*u)
            projected=np.rint(p[:,:,:2]/(4.38-p[:,:,2:])*[zoom,-zoom]+[640,353]).astype('int32')
            img=bg.copy()
            cv2.ellipse(img,(640,626),(215,32),0,0,360,(24,22,11),-1,cv2.LINE_AA)
            cv2.ellipse(img,(640,623),(222,33),0,0,360,(111,142,111),1,cv2.LINE_AA)
            for m in np.argsort(z):cv2.fillConvexPoly(img,projected[m],color[m].tolist(),lineType=cv2.LINE_AA)
            proc.stdin.write(memoryview(img))
    finally:
        proc.stdin.close();rc=proc.wait()
    if rc:raise RuntimeError('原创镜头制作中止')
def create(doc,root):
    root=Path(root);root.mkdir(parents=True,exist_ok=True);made=[]
    for kind in requests(doc):
        spec=FORMS[kind];key='mesh-'+kind+'-'+fingerprint([spec,sha(__file__)])[:9];path=root/(key+'.mp4');meta=path.with_suffix('.json')
        if meta.exists():
            m=read(meta)
            if m['sha256']!=sha(path):raise ValueError('制作资产被替换')
        else:
            if path.exists():raise ValueError('有未核验资产，保留原文件')
            solid(kind,path)
            m=dict(id=key,file=path.name,kind='video',keywords=spec['terms'],approved=True,verified=False,generated=True,source='程序生成三维模型',rights='原创几何示意',**probe(path))
            save(meta,m)
        made.append(m)
    return made
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--director',required=True);p.add_argument('--root',required=True)
    a=p.parse_args();print([q['id'] for q in create(read(a.director),a.root)])
