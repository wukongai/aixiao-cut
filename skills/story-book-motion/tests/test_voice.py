"""The host reads the story. The same contract drives every style and local actor."""
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
import json
import shutil
import wave
import subprocess
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from story_data import ROOT, load, save, segment
from animation import defaults
from performance import verify_project, ROLE, check, selection, director_request, local_direction, read_clips, sha, PAUSES

LINES=['我推开了那扇门。','灯怎么还亮着？','父亲把钥匙递给我。','欢迎回家。']


def plan():
    return dict(lines=LINES,speaker='Serena',narrator='返乡人',reason='认出熟悉的动作',tone='低声回忆',
                scenes=[dict(delivery=d,pace=p,pause=q) for d,p,q in zip(
                    ['平实开场','尾音上扬','停顿后放轻','温柔落下'],['normal','brisk','calm','calm'],
                    ['short','long','short','medium'])])


def reject(f):
    try:f()
    except ValueError:return
    raise AssertionError('错误方案未拦截')


def test_manuscript():
    p=plan()
    assert check(p,LINES)==p
    reject(lambda:check(p,LINES[::-1]))
    for key,bad in [('speaker',''),('reason',''),('scenes',p['scenes'][:3]),('command','run')]:
        reject(lambda:check(dict(p,**{key:bad}),LINES))
    for key,bad in [('pace','fastest'),('pause',100),('delivery',LINES[1])]:
        other=plan()
        other['scenes'][1][key]=bad
        reject(lambda:check(other,LINES))
    reject(lambda:check(dict(p,scenes=[p['scenes'][0]]*4),LINES))
    assert all(defaults(s)['voice']=='auto' for s in 'DE')
    durations=[2,1.6,2.3,1.7]
    board=segment(dict(lines=LINES),durations,pauses=[PAUSES[s['pause']] for s in p['scenes']])
    for i,gap in enumerate((.32,.92,.32)):
        assert abs(board['cues'][i+1][0]-board['cues'][i][1]-.016-gap)<.001


def test_choice_only():
    # Local responses cannot change spoken text, endpoint or runtime.
    lines=['清早，我赶上了第一班车。',*LINES[1:]]
    req=director_request(lines)
    assert json.loads(req['prompt'])['四句原稿']==lines
    assert 'style' not in req and 'model' not in req['format']['properties']
    def result(voice):
        cast={ROLE:'讲述人','合适声线':voice,'叙述者明显性别':'未明示'}
        reading=dict(evidence=2,tone='平实',scenes=plan()['scenes'])
        return [json.dumps(dict(done=True,response=json.dumps(data))).encode() for data in (cast,reading)]
    with mock.patch('http.client.HTTPConnection') as client:
        response=client.return_value.getresponse.return_value
        response.status=200
        for voice,speaker in [('女性，柔和舒缓','Serena'),('男性，成熟低沉','Uncle_fu')]:
            response.read.side_effect=result(voice)
            out=local_direction(lines)
            assert out['speaker']==speaker and out['lines']==lines and lines[1] in out['reason']
        response.read.side_effect=result('unknown')
        reject(lambda:local_direction(lines))
        assert all(c.args[:2]==('127.0.0.1',11434) for c in client.call_args_list)
        response.status=502
        reject(lambda:local_direction(lines))


def test_voice_contract():
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        save(d/'script.json',dict(lines=LINES))
        save(d/'plan.json',plan())
        def cli(*args,ok=True):
            r=subprocess.run([sys.executable,'-B',str(ROOT/'scripts/run_story.py'),'--story','script.json',*args],
                cwd=d,text=True,capture_output=True,timeout=12)
            assert (r.returncode==0)==ok,r.stderr
            return json.loads(r.stdout) if ok else r.stderr
        for style in 'ABCDE':
            base=['--style',style]
            p=cli(*base)
            assert p['voice']['status']=='needs_direction' and 'Tingting' not in str(p)
            q=cli(*base,'--voice-plan','plan.json')
            assert q['voice']['plan']==plan()
            assert cli(*base,'--auto-voice')['voice']['status']=='pending'
        assert cli('--tts','Tingting')['voice']['source']=='system'
        cli('--voice-plan','plan.json','--tts','Tingting',ok=False)
        cli('--auto-voice','--speech','other',ok=False)
        assert 'Qwen3' in cli('--voice-only','--auto-voice','--voice-model',tmp,'--out','bad',ok=False)
        assert not (d/'bad').exists()
        assert sorted(p.name for p in d.iterdir())==['plan.json','script.json']
        save(d/'preset.json',dict(defaults('D'),voice='Tingting'))
        assert cli('--preset','preset.json')['voice']['source']=='unassigned'
        save(d/'script.json',dict(lines=LINES[::-1]))
        assert '不一致' in cli('--voice-plan','plan.json',ok=False)


def test_clip_binding():
    with tempfile.TemporaryDirectory() as name:
        d=Path(name)
        assert read_clips(d,LINES) is None
        save(d/'voice-plan.json',plan())
        reject(lambda:read_clips(d,LINES))
        files=[d/f'0{i}.wav' for i in range(1,5)]
        for f in files:f.write_bytes(f.name.encode())
        save(d/'voice-receipt.json',dict(plan=sha(d/'voice-plan.json'),clips=[sha(f) for f in files]))
        args=SimpleNamespace(speech=d,mix=None,tts=None,voice_plan=None,auto_voice=False)
        assert selection(args,LINES)['plan']==plan()
        reject(lambda:read_clips(d,LINES[::-1]))
        files[1].write_bytes(b'changed')
        reject(lambda:read_clips(d,LINES))


def test_final_audio():
    from story_render import decode_voice
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        sound=d/'sound.wav'
        def clip(n,sample):
            with wave.open(str(sound),'wb') as f:
                f.setnchannels(1)
                f.setframerate(48000)
                f.setsampwidth(2)
                f.writeframes(sample*n)
        clip(16000,b'\x00\x06')
        if shutil.which('ffmpeg'):
            reject(lambda:decode_voice(sound))
            clip(30000,b'\x00\x00')
            reject(lambda:decode_voice(sound))
            clip(30000,b'\x00\x06')
            assert len(decode_voice(sound))==60000
        key=d/'voice-plan.json'
        save(key,plan())
        save(d/'qa-manifest.json',dict(voice_plan=sha(key),sound=sha(sound)))
        verify_project(d)
        save(key,dict(plan(),tone='快'))
        reject(lambda:verify_project(d))
        save(key,plan())
        clip(32000,b'\x00\x05')
        reject(lambda:verify_project(d))


if __name__=='__main__':
    test_manuscript();test_choice_only();test_voice_contract();test_clip_binding();test_final_audio()
    print(json.dumps(dict(passed=True,cases=['voice-context','same-style','original','silence','local-guard'])))
