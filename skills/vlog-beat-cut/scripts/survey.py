"""Local contact sheet for the host's visual pass before framing or labeling."""
import json,subprocess as sp
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import cv2,numpy as np
from scout import FF,SAFE,inspect


def strip(pair):
    num,file,m=pair
    cols=8; w,h=236,212
    dt=m['seconds']/cols
    vf=f'fps={1/dt:.8f},scale={w}:{h-26}:force_original_aspect_ratio=decrease,pad={w}:{h-26}:(ow-iw)/2:(oh-ih)/2,format=bgr24'
    frames=sp.check_output([*FF,*SAFE,'-i',str(file),'-frames:v',str(cols),'-vf',vf,'-f','rawvideo','-'],stderr=sp.PIPE,timeout=120)
    a=np.frombuffer(frames,np.uint8).reshape(-1,h-26,w,3)
    result=np.zeros((h,cols*w,3),np.uint8)
    for j,im in enumerate(a):
        result[0:h-26,j*w:(j+1)*w]=im
        cv2.putText(result,f'{num+1}  /  {(j+.5)*dt:.2f}s',(j*w+58,h-7),0,.53,(168,239,255),1,cv2.LINE_AA)
    return result


def make(files,folder):
    meta=inspect(files)
    with ThreadPoolExecutor(max_workers=2) as pool:
        strips=list(pool.map(strip,[(k,f,meta[k]) for k,f in enumerate(files)]))
    if not cv2.imwrite(str(folder/'contacts.jpg'),np.vstack(strips)):raise ValueError('无法保存选镜图。')
    with (folder/'media.json').open('x',encoding='utf-8') as f:
        json.dump(meta,f,ensure_ascii=False)
    return dict(status='inspected',clips=[x['name'] for x in meta],sheet=str(folder/'contacts.jpg'))


if __name__=='__main__':
    print(json.dumps({'ok':callable(make)}))
