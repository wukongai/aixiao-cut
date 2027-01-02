"""Local MuseTalk adapter. Input is a consented synthetic rig only, never borrowed likeness or audio.
Images are patches indexed by the new voice's frame times. No stock performance or gesture loops."""
from pathlib import Path
import json,sys,time,argparse,subprocess as sp,os,math
from source import read,save,sha
import numpy as np,cv2
def run():
    p=argparse.ArgumentParser()
    for k in ('driver','portrait','voice','out'):p.add_argument('--'+k,required=True)
    p.add_argument('--device',choices=['mps','cpu'],default='cpu');p.add_argument('--hop',type=int,choices=[1,2,3],default=2)
    p.add_argument('--bench',type=int);p.add_argument('--fps',type=int,default=25)
    p.add_argument('--threads',type=int,default=6);p.add_argument('--batch',type=int,default=6)
    p.add_argument('--from-second',type=int,default=0);p.add_argument('--end-second',type=int)
    a=p.parse_args()
    if a.fps!=25:raise ValueError('口型驱动以 25 帧为准')
    art=Path(a.portrait).resolve(strict=True)
    cfg=read(art.with_suffix('.json'))
    if cfg['kind']!='fictional' or not cfg['approved'] or sha(art)!=cfg['sha256']:raise ValueError('仅使用已确认的原创虚拟人物')
    folder=Path(a.out);folder.mkdir(parents=True,exist_ok=True)
    info=dict(art=sha(art),voice=sha(Path(a.voice)),hop=a.hop,fps=a.fps,box=cfg['face_box'],device=a.device)
    if (folder/'binding.json').exists():
        if info!=read(folder/'binding.json'):raise ValueError('输入已变，应使用新目录')
    else:save(folder/'binding.json',info)
    os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',TOKENIZERS_PARALLELISM='false',MPLCONFIGDIR=str(folder.resolve()/'mpl'),PYTORCH_ENABLE_MPS_FALLBACK='1')
    model=Path(a.driver).resolve(strict=True)
    if not (model/'musetalk/utils/audio_processor.py').is_file():raise ValueError('请指向已安装的 MuseTalk 工程')
    sys.path.insert(0,str(model))
    import torch
    from musetalk.models.vae import VAE
    from musetalk.models.unet import UNet,PositionalEncoding
    from musetalk.utils.audio_processor import AudioProcessor
    from transformers import WhisperModel
    torch.manual_seed(817);torch.set_num_threads(a.threads);cv2.setNumThreads(1)
    bg=cv2.imread(str(art),-1)
    bg=(bg[:,:,:3]*(bg[:,:,3:]/255)+np.array([64,52,41])*(1-bg[:,:,3:]/255)).astype('uint8')
    x1,y1,x2,y2=info['box']
    chip=cv2.resize(bg[y1:y2,x1:x2],(256,256),interpolation=cv2.INTER_AREA)
    out=sp.check_output(['ffmpeg','-v','error','-i',str(Path(a.voice).resolve(strict=True)),'-ar','16000','-ac','1','-f','s16le','-'])
    speech=np.frombuffer(out,dtype='<i2').astype('float32')/32768.
    n=math.ceil(len(speech)/640)
    if a.end_second:n=min(n,a.end_second*25)
    if a.bench:n=min(n,a.bench)
    dev=torch.device(a.device)
    dtype=torch.float16 if a.device=='mps' else torch.float32
    start=time.time();root=model/'models'
    with torch.inference_mode():
        ap=AudioProcessor(str(root/'whisper'))
        wh=WhisperModel.from_pretrained(str(root/'whisper'),local_files_only=True).to('cpu').eval()
        vae=VAE(model_path=str(root/'sd-vae'))
        vae.vae=vae.vae.to(device=dev,dtype=dtype).eval()
        pe=PositionalEncoding(d_model=384).to(device=dev,dtype=dtype).eval()
        unet=UNet(str(root/'musetalkV15/musetalk.json'),str(root/'musetalkV15/unet.pth'),device=torch.device('cpu'))
        net=unet.model.to(device=dev,dtype=dtype).eval()
        z=vae.get_latents_for_unet(chip).to(dev,dtype=dtype);step=torch.tensor([0],device=dev)
        print('ready',round(time.time()-start,2),'frames',n,flush=True)
        done=0;bs=a.batch;clock=time.time()
        for f in range(a.from_second*25,n,600):
            stop=min(n,f+600)
            path=folder/('chunk-%07d.npz'%f)
            ids=list(range(f,stop,a.hop))
            if path.is_file():
                with np.load(path) as data:
                    if data['ids'].tolist()==ids and len(data['patch'])==len(ids):continue
                raise ValueError('分块不一致')
            left=max(0,f-50)
            segment=speech[left*640:(stop+50)*640]
            if len(segment)<16000:segment=np.pad(segment,(0,16000-len(segment)))
            features=[ap.feature_extractor(segment,return_tensors='pt',sampling_rate=16000).input_features]
            em=ap.get_whisper_chunk(features,torch.device('cpu'),torch.float32,wh,len(segment),fps=25)
            imgs=[]
            for i in range(0,len(ids),bs):
                group=ids[i:i+bs];slot=[min(j-left,len(em)-1) for j in group]
                audio=pe(em[slot].to(dev,dtype=dtype))
                pred=net(z.repeat(len(group),1,1,1),step,encoder_hidden_states=audio).sample
                patches=vae.decode_latents(pred)
                if np.min(np.std(patches,axis=(1,2,3)))<7:raise ValueError('无有效嘴形')
                imgs.extend(patches[:,153:254,24:240,:])
                done+=len(group)
                if i%(bs*10)==0:print('progress',group[-1],round(done/(time.time()-clock),3),'patch/s',flush=True)
            tmp=path.with_suffix('.part')
            with tmp.open('wb') as fd:np.savez(fd,ids=ids,patch=np.asarray(imgs,dtype=np.uint8))
            tmp.rename(path)
            print('block',f,stop,done,round(time.time()-clock,1),flush=True)
if __name__=='__main__':run()
