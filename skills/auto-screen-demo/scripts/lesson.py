"""Turn an operation goal into one checked capture and a synchronized lesson."""
import importlib.util
import sys
from pathlib import Path
import re
import shutil
import subprocess
from urllib.parse import urlsplit

from engine.screen_request import save,read
from engine.screen_parts import load

WORKER=Path(__file__).with_name('capture.cjs')
URL=r'https:/{2}[^\s，。；「“【、]+'
QUOTE=r'[「“【"]([^」”】"\n]{1,80})[」”】"]'
UNSAFE=r'发送|提交|授权|发帖|付款|删除|登录|下单|上传|密码|验证码|发布|购买|清空|开通|绑定|付费|改权限'

def numbered(url,text,assets):
    """Handle explicitly numbered offline practice steps with plain labels, no CSS from users."""
    items=re.split(r'(?<!\d)(?:第\s*)?(?:[1-5一二三四五])(?:\s*步[、.：: ]*|[.)、．]\s*)',text)
    if not 2<=len(items)-1<=5:return None
    steps=[]
    previous=None
    for raw in items[1:]:
        vals=re.findall(QUOTE,raw)
        action=re.sub(QUOTE,'',raw).strip(' \n，。,：:；;')
        if len(vals)>2 or not vals:return None
        if any(re.search(r'[<>{}\[\]@]|https?:|验证码|密码|token|secret|\d{8,}',t,re.I) for t in vals):return None
        name=vals[-1]
        if re.fullmatch(r'(?:在|往|向|给)?(?:输入框|编辑器|编辑区|文本框|搜索框)?(?:中|里|内|末尾)?(?:继续|再|接着)?(?:输入|写入|填写|追加|补上|加上)(?:文字|内容)?',action):
            more=bool(re.search('再|继续|追加|补上|加上|末尾',action))
            field=vals[0] if len(vals)>1 else ''
            if more and (previous is None or previous[0]!=field):return None
            content=(previous[1] if more else '')+name
            label='继续输入' if more else '输入示例文字'
            point=field or '编辑区'
            steps.append(dict(action='type' if more else 'fill',selector='@field',field=field,value=name,
                              expect=dict(value=content),label=label,tip=point[:16],
                              say=('接着在原文后面补上' if more else '在'+point+'里输入')+name+'。'))
            previous=field,content
        elif len(vals)==1 and re.fullmatch(r'(?:再|然后|接着)?(?:点击|单击|切换到|选择|点开)(?:按钮|选项卡|选项)?',action):
            if re.search(UNSAFE,name):raise ValueError('不允许操作风险控件')
            steps.append(dict(action='click',selector='@button',field=name,label='选择'+name[:13],
                              tip='核对当前选项',say='现在点击'+name+'，看一下界面有什么变化。'))
            previous=None
        elif len(vals)==1 and re.fullmatch(r'(?:最后|再|然后)?(?:核对|确认|查看|检查|找到|看)(?:右侧|左侧|页面|结果|预览区|预览|页面上|屏幕上|已经|显示|出现|有|文字|是否|内容|是|为|中|里|的|包含|能看到|可以看到)*',action):
            steps.append(dict(action='check',selector='@result',field=name,expect=dict(exact=name),
                              label='核对页面结果',tip='对照显示内容',say='这里已经显示了'+name+'，和我们要的结果一致。'))
        else:return None
    if not steps or steps[-1]['action']!='check':return None
    return dict(url=url,assets=assets,title='跟着操作看结果',steps=steps,offline=True)
def infer(text):
    """Only infer reversible actions with an observable result. Never infer a submit."""
    urls=re.findall(URL,text)
    if len(urls)!=1:return None
    url=urls[0].rstrip('.,')
    u=urlsplit(url)
    if u.username or u.password or u.port or u.query or u.fragment or '@' in text:
        raise ValueError('请使用不带账号、查询参数和凭证的公开练习页')
    head=re.sub(QUOTE,'',re.sub(URL,'',text))
    if re.search(UNSAFE,re.sub(r'(?:不需要|无需|不用|不|别)(?:自动)?(?:登录|注册|提交|支付|上传|删除|发送|发布)', '',head)):
        raise ValueError('录屏只支持已获准的公开练习操作，不能执行账号或提交操作')
    static=['https://fastly.jsdelivr.net','https://cdn.bootcdn.net'] if u.hostname=='markdown.com.cn' and u.path=='/editor/' else []
    seq=numbered(url,re.sub(URL,'',text),static)
    if seq:return seq
    terms=re.findall(QUOTE,text)
    if not (re.search('一级标题|大标题|H1',head,re.I) and len(terms) in (1,2,3)):return None
    title=terms[0]
    if not re.search(QUOTE+r'(?:\s*为|\s*写成|\s*作为|\s*设为|\s*设置成|\s*做成|\s*改成|\s*设成|\s*是)?\s*(?:一级标题|大标题|H1)|(?:一级标题|大标题|H1).{0,5}'+QUOTE,text,re.I):return None
    if any(re.search(r'[<>{}\[\]@*_#'+"|\x60"+r']|https?:|验证码|密码|token|secret|\d{8,}',t,re.I) for t in terms):return None
    if len(title)>28 or (len(terms)==3)!=bool(re.search('加粗|粗体',head)):return None
    # Reject unaccounted commands rather than quietly finishing a shorter tutorial.
    if re.search('导出|下载|斜体|列表|链接|表格|二级标题|插入|点击|点开|配图|保存到|换行符|划线|复制|粘贴|勾选|滚|滑动|切换|跳转|选择|选中|单击|返回|刷新|拖动|折叠|展开|撤销|关闭|截图|搜索|排序|筛选|预览模式|下拉|跳到|另存',head):return None
    if len(re.findall('打开',head))>1:return None
    if re.search(r'(?:然后|接下来|之后|最后|并且|并|再)(?!\s*(?:核对|检查|看|确认|预览|加粗|在下一段|写正文|录成|配音|录屏|设为|把.{0,6}加粗))',head):return None
    if len(terms)>1 and not re.search('正文|一段|下一行|段落|另起',head):return None
    if len(terms)==3 and (terms[1].count(terms[2])!=1 or not re.search('加粗|粗体',text.split(terms[1],1)[-1])):return None
    first='# '+title
    st=[dict(action='fill',selector='@editor',value=first,line=0,
             expect=dict(selector='@heading',exact=title),hold=.8,label='写出一级标题',
             tip='一个井号，后面留一个空格',
             say='井号后面记得空一格，再写'+title+'，这才是一级标题。')]
    result=dict(heading=title)
    if len(terms)>1:
        body=terms[1]
        result['body']=body
        source=body
        if len(terms)==3:
            emphasis=terms[2]
            result['bold']=emphasis
            source=body.replace(emphasis,'**'+emphasis+'**')
            tip='两边各两个星号'
            speech='空一行写正文，给'+emphasis+'两边各加两个星号，就能突出这个词。'
            label='只强调关键词'
        else:
            tip='空行分开标题和正文'
            speech='接着空一行，写上'+body+'。这样正文和标题就分开了。'
            label='另起一段'
        st.append(dict(action='type',selector='@editor',line=2,value='\n\n'+source,hold=.8,
                       expect=dict(selector='@paragraph',exact=body),label=label,tip=tip,say=speech))
    if 'bold' in result:
        check='再看预览，标题变大了，正文里只有'+result['bold']+'加粗，星号也消失了。'
        tip='只让重点变粗'
    elif 'body' in result:
        check='看预览，标题在上，正文另起一段。井号已经变成了标题格式。'
        tip='确认正文和标题分开'
    else:
        check='看预览，'+title+'已经换成大标题，前面的井号也消失了。'
        tip='确认井号已变成标题格式'
    st.append(dict(action='check',selector='@paragraph' if 'body' in result else '@heading',
                   expect=dict(**result),label='核对预览',tip=tip,say=check,hold=1.55))
    # This practice page needs two static CDNs. Other origins are never inferred.
    return dict(title='标题和重点怎么写' if 'bold' in result else '分清标题和正文' if 'body' in result else '写出一级标题',
                url=url,offline=True,assets=static,steps=st)

def narrative(q):
    steps=[]
    for i,s in enumerate(q['steps'],1):
        label=s.get('label','').strip()
        reason=s.get('risk') or s.get('why')
        outcome=s.get('result')
        phrase=s.get('say') or '。'.join(filter(None,(s.get('instruction') or label,reason,outcome)))
        if not label or not phrase or len(phrase)<5 or len(phrase)>160:
            raise ValueError(f'请由 Codex 补全第 {i} 步的操作和讲解')
        row=dict(label=label,tip=s.get('tip') or (reason or outcome or '')[:19],say=phrase)
        for k in ('zoom','pointer','highlight','cue','start','direction'):
            if k in s:row[k]=s[k]
        if s.get('selector') in ('@heading','@paragraph','@editor'):
            row.setdefault('zoom',3.4 if s['selector']=='@editor' else 3.1)
        steps.append(row)
    return dict(title=q.get('title') or '操作演示',steps=steps,show_export=bool(q.get('show_export')))

def invoke(args,timeout):
    try:
        p=subprocess.run(args,capture_output=True,timeout=timeout)
    except subprocess.TimeoutExpired:
        raise ValueError('录制超时，未生成成片。请重新核对页面和操作') from None
    if p.returncode:
        msg=p.stderr.decode('utf-8','replace').splitlines()
        hint=next((v for v in msg if re.fullmatch(r'[\u4e00-\u9fff A-Za-z0-9，。、]{2,100}',v) and re.search('[一-龥]',v)),None)
        raise ValueError(hint or '页面或录制环境不可用，请核对 Chromium、网络与真实控件。未通过验证，不出片')

def record(q,dest):
    if not shutil.which('node'):raise ValueError('缺少 Node，无法采集网页')
    save(dest/'lesson.json',q)
    args=['node',str(WORKER)]
    f=str(dest/'lesson.json')
    invoke([*args,'--check',f],25)
    module=importlib.util.find_spec('playwright')
    driver=Path(module.origin).parent/'driver/package' if module and module.origin else None
    # Codex may already provide Playwright through a different Python on PATH.
    if not driver and shutil.which('python3') and Path(shutil.which('python3')).absolute()!=Path(sys.executable).absolute():
        probe=subprocess.run(['python3','-I','-B','-c',
                              'import importlib.util; print(importlib.util.find_spec("playwright").origin)'],
                             capture_output=True,timeout=12,text=True)
        if not probe.returncode and Path(probe.stdout.strip()).is_absolute():
            driver=Path(probe.stdout.strip()).parent/'driver/package'
    target=dest/'capture'
    args.extend(['--record',f,str(target)])
    if driver and (driver/'index.js').is_file():args.append(str(driver))
    invoke(args,360)
    actual=read(target/'take.json')
    actions=load('auto-screen-demo','trace').check(actual)
    if len(actions)!=len(q['steps']) or any(a['action']!=s['action'] for a,s in zip(actions,q['steps'])):
        raise ValueError('真实动作和讲解数量或顺序不一致')
    return str(target)
