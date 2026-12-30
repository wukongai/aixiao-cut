"""Student utterances only. No external assets, network, model or renderer required."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from story_data import ROOT, edit, scene, save, load, illustration_preset, restore_illustration, segment
from story_request import parse_request, resolve
from animation import direction
from story_render import digest

NAMES=['治愈水彩绘本','国风新中式水墨','黑白极简心理漫画','水墨代码动画','黑白心理漫画代码动画']
SHORT='他站在风里，打开手心，一片叶子飞过，落在远处。'


def run(wd,*args,ok=True):
    r=subprocess.run([sys.executable,'-B',str(ROOT/'scripts/run_story.py'),*args],text=True,
                     cwd=wd,capture_output=True,timeout=12)
    assert (r.returncode==0)==ok,r.stderr
    if ok:return json.loads(r.stdout)


def test_names():
    for code,name in zip('ABCDE',NAMES):
        assert resolve(name)==resolve('【'+name+'】模板')==code
        for title in (name,'【'+name+'】', '`【'+name+'】`模板'):
            for prefix in ['','用 story-book-motion 的','用 `story-book-motion` 的 ']:
                assert parse_request(prefix+title+'，把下面这段内容做成视频：'+SHORT)==(code,SHORT)
    assert parse_request('用治愈水彩绘本做这个故事')==('A','')
    assert resolve('《春水》')=='D' and resolve('一个句号')=='E'
    assert resolve('黑白极简心理漫画')=='C'
    assert parse_request('黑白心理漫画代码动画：他说：用水墨代码动画。')==('E','他说：用水墨代码动画。')
    for token,code in [('《春水》','D'),('《一个句号》','E'),('D','D'),('【B】','B'),('story-graphic-mono','C')]:
        assert parse_request('用 story-book-motion 的'+token+'，把下面这段内容做成视频：夏天。')==(code,'夏天。')
    assert parse_request('用《春水》做这个故事')==('D','')
    assert parse_request('国风新中式水墨+女孩眨眼，纸船离岸。')==('B','女孩眨眼，纸船离岸。')
    assert parse_request('静态图片运镜+水墨：'+SHORT)==('B',SHORT)
    assert parse_request('镜头动')==('A','')
    assert parse_request('画里的人或物自己动')==('D','')
    assert resolve('水墨')=='B' and resolve('心理漫画')=='C'
    for title,expected in [
        ('水墨','B'),('黑白心理漫画','C'),('水墨，让船动','D'),
        ('水墨，不要让人物动','B'),('心理漫画，别让人物动','C'),('水墨，让画中人走起来','D'),('国风新中式水墨，让画面里的小船动起来','D'),
        ('黑白极简心理漫画，女孩眨眼','E'),('水墨，人物不动，只让镜头动起来','B'),
        ('黑白极简心理漫画，不要代码动画','C'),('水墨，镜头推近','B'),
        ('国风新中式水墨代码动画','D'),('黑白心理漫画代码动画','E')]:
        assert parse_request(title+'：人物要动起来。')==(expected,'人物要动起来。')
    for raw in ('水墨代码动画或黑白心理漫画代码动画','无此风格',''):
        try:resolve(raw)
        except ValueError:continue
        raise AssertionError(raw)


def test_new_story():
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)
        groups=run(wd,'--list-styles')['scene_types']
        assert [(s['engine'],len(s['styles'])) for s in groups]==[('hyperframes',3),('canvas',2)]
        for name,code in zip(NAMES,'ABCDE'):
            answer=run(wd,'--intent',name)
            assert answer['style']==code and answer['status']=='needs_content'
            assert answer['engine']==('canvas' if code in 'DE' else 'hyperframes')
        question=run(wd,'--intent','story-book-motion')
        assert 'styles' not in question and [s['scene_name'] for s in question['scene_types']]==['静态插画运镜','代码动画']
        for phrase,engine in [('静态图片运镜','hyperframes'),('【静态插画运镜】','hyperframes'),('让人物动起来','canvas'),('代码动画','canvas')]:
            reply=run(wd,'--intent',phrase+'：'+SHORT)
            assert reply['engine']==engine and ''.join(reply['lines'])==SHORT
            assert ('frames' in reply)==(engine=='hyperframes')
            assert ('motion' in reply)==(engine=='canvas')
            run(wd,'--intent',phrase,'--render','--out','unconfirmed',ok=False)
        reply=run(wd,'--intent','治愈水彩绘本，让画中的道具动起来')
        assert reply['status']=='needs_input' and reply['engine']=='canvas' and reply['styles']==NAMES[3:]
        assert run(wd,'--intent','用治愈水彩绘本做这个故事')['status']=='needs_content'
        for title,code,mode in [('水墨代码动画','D','style'),('黑白心理漫画代码动画','E','character')]:
            simple=run(wd,'--intent',title+'：她决定晚点再回消息。')
            assert simple['status']=='adapt_manuscript' and simple['style']==code and not simple['ready']
            assert run(wd,'--intent',title)['status']=='needs_content'
            p=run(wd,'--intent',f'用 story-book-motion 的【{title}】，把下面这段内容做成视频：{SHORT}')
            assert p['style']==code and p['mode']==mode and ''.join(p['lines'])==SHORT
            assert not p['policy']['reuse_shots'] and p['voice']['status']=='needs_direction'
            assert len(p['motion']['briefs'])==4 and not p['ready']
            run(wd,'--intent',title+'：一句话','--render','--out','bad',ok=False)
        assert not list(wd.iterdir())


def test_picture_presets():
    for code in 'ABC':
        before=[scene(code,i) for i in range(4)]
        for who in ['全片','第一幕','第二幕','第三幕','第四幕']:
            for what,pace in [('慢一点',.75),('快一点',1.35)]:
                changes=direction(who+what)
                edit(before,changes)
                after=edit(before,[e.replace('speed=','pace=') for e in changes])
                assert restore_illustration(illustration_preset(after))==after
                for i,row in enumerate(after):
                    target=who in ('全片','第'+'一二三四'[i]+'幕')
                    assert row==(dict(before[i],pace=pace) if target else before[i])
    old=[scene('A',i) for i in range(4)]
    looks=edit(old,direction('第三幕慢一点，第二幕点缀色改成湖蓝'))
    spec=illustration_preset(looks)
    assert restore_illustration(spec)==looks
    assert looks[0]==old[0] and looks[3]==old[3] and looks[2]['camera']!=old[2]['camera']
    assert looks[1]['palette']['accent']=='#2385a4'
    assert 'lines' not in str(spec) and 'voice' not in str(spec)
    with tempfile.TemporaryDirectory() as tmp:
        wd=Path(tmp)
        save(wd/'style.json',spec)
        (wd/'story.txt').write_text(SHORT,encoding='utf8')
        board=run(wd,'--story','story.txt','--preset','style.json','--save-preset','晚风')
        assert board['style']=='A' and board['preset']=='晚风' and board['voice']['status']=='needs_direction'
        run(wd,'--story','story.txt','--save-preset','../bad',ok=False)
        # A plain picture edit retains the mix. A voice change must have separate tracks.
        project=wd/'project'
        project.mkdir()
        for i in range(4):(project/f'0{i+1}.png').write_bytes(bytes([i]))
        save(wd/'looks.json',looks)
        save(wd/'story.json',segment(dict(lines=board['lines']),[3]*4))
        (wd/'sound.wav').write_bytes(b'mix')
        save(wd/'qa-manifest.json',dict(passed=True,premixed=True))
        assert run(wd,'--from-project',tmp,'--direction','第三幕慢一点')['voice']['source']=='mix'
        run(wd,'--from-project',tmp,'--auto-voice',ok=False)
        (wd/'music.wav').write_bytes(b'music')
        save(wd/'qa-manifest.json',dict(passed=True,premixed=False,music=digest(wd/'music.wav')))
        assert run(wd,'--from-project',tmp,'--auto-voice')['voice']['source']=='local'
        assert load(wd/'looks.json')==looks and (wd/'sound.wav').read_bytes()==b'mix'


if __name__=='__main__':
    test_names();test_new_story();test_picture_presets()
    print(json.dumps(dict(passed=True,cases=['exact-styles','utterances','adapt','old-aliases','edits','voice','preset'])))
