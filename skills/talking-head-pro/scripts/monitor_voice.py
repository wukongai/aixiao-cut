"""Precompute alignment for completely signed batches. Never start a voice job."""
import argparse,time
from pathlib import Path
from source import read
from chapter_voice import signed_audio
from clockbook import check_part
def watch(work,model,wait):
    work=Path(work);base=work/'batches';plan=read(base/'parts.json')
    for row in plan['parts']:
        path=base/(row['name']+'.ok.json');end=time.monotonic()+wait
        while not path.is_file():
            if time.monotonic()>=end:raise TimeoutError('未收到分段回执 '+row['name'])
            time.sleep(15)
        item=read(path);signed_audio(base,item,plan['template'],row)
        q=check_part(base,item,model,work/'asr')
        print(row['name'],q['ms'],q['coverage'],[(x['text'],x['short']) for x in q['review']],flush=True)
    print('alignment ready',len(plan['parts']),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--work',required=True);p.add_argument('--model',required=True);p.add_argument('--wait',type=int,default=1800)
    watch(**vars(p.parse_args()))
