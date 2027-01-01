"""Read only the selected exercise window in a macOS VM. The host owns UI actions and the lock."""
import base64
import json
import re
import subprocess as sp
from pathlib import Path
import tempfile
import time

def command(args):
    r=sp.run(args,timeout=8,capture_output=True)
    if r.returncode:raise ValueError('无法验证授权的前台窗口')
    return r.stdout.decode().strip()

def check_guest():
    if command(['/usr/sbin/sysctl','-n','kern.hv_vmm_present'])!='1':
        raise ValueError('仅在已授权的虚拟机内录制')

def front():
    """Query the frontmost process. Never take a whole-screen fallback."""
    check_guest()
    import ctypes as c
    import plistlib
    ag=c.CDLL('/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices')
    cf=c.CDLL('/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation')
    js="""ObjC.import('AppKit'); var a=$.NSWorkspace.sharedWorkspace.frontmostApplication;
    JSON.stringify(a.isNil() ? [null,null] : [a.bundleIdentifier.js, a.processIdentifier])"""
    app,pid=json.loads(command(['/usr/bin/osascript','-l','JavaScript','-e',js]))
    if not app or not pid:raise ValueError('客体没有可确认的前台应用，不操作界面')
    ptr=c.c_void_p
    windows=ag.CGWindowListCopyWindowInfo
    windows.restype=ptr; windows.argtypes=[c.c_uint,c.c_uint]
    todata=cf.CFPropertyListCreateData
    todata.restype=ptr; todata.argtypes=[ptr,ptr,c.c_long,c.c_long,ptr]
    cf.CFRelease.argtypes=[ptr]
    cf.CFDataGetLength.argtypes=[ptr];cf.CFDataGetLength.restype=c.c_long
    cf.CFDataGetBytePtr.argtypes=[ptr];cf.CFDataGetBytePtr.restype=ptr
    items=windows(17,0)
    if not items:raise ValueError('无可用的窗口')
    data=todata(None,items,200,0,None)
    cf.CFRelease(items)
    if not data:raise ValueError('无法读取窗口信息')
    try:
        rows=plistlib.loads(c.string_at(cf.CFDataGetBytePtr(data),cf.CFDataGetLength(data)))
        return dict(bundle=app,windows=[[int(w['kCGWindowNumber']),w.get('kCGWindowName',''),w['kCGWindowBounds']] for w in rows
                if w['kCGWindowOwnerPID']==pid and w['kCGWindowLayer']==0 and w['kCGWindowBounds']['Width']>120])
    finally:cf.CFRelease(data)

class Recorder:
    """Use only inside a verified, continuously locked session. The caller never supplies shell input."""
    def __init__(self,bundle,title):
        check_guest()
        if not re.fullmatch(r'[A-Za-z0-9.-]{3,140}',bundle) or not title:raise ValueError('缺少明确的练习窗口')
        self.bundle,self.title=bundle,title
        self.window=self.selected()
        self.frames=[];self.actions=[]
        self.zero=time.monotonic()

    def selected(self):
        state=front()
        matches=[row for row in state['windows'] if row[1]==self.title]
        if state['bundle']!=self.bundle or len(matches)!=1 or state['windows'][0]!=matches[0]:
            raise ValueError('已离开指定练习窗口，停止录制')
        return matches[0]

    def clock(self):return round(time.monotonic()-self.zero,4)

    def frame(self):
        if self.selected()!=self.window or len(self.frames)>=300:raise ValueError('窗口已切换或本段过长')
        with tempfile.TemporaryDirectory() as d:
            jpg=Path(d)/'window.jpg'
            command(['/usr/sbin/screencapture','-x','-o','-t','jpg','-l'+str(int(self.window[0])),str(jpg)])
            if not jpg.is_file() or jpg.stat().st_size>8000000 or self.selected()!=self.window:
                raise ValueError('取帧失败或当前窗口已变化')
            self.frames.append([self.clock(),base64.b64encode(jpg.read_bytes()).decode('ascii')])

    def begin(self,action):
        if action not in ('view','check','scroll','select','type','click'):raise ValueError('录制动作无效')
        if self.actions and 'end' not in self.actions[-1]:raise ValueError('上一操作未结束')
        self.frame()
        self.actions.append(dict(action=action,before=self.frames[-1][0],at=self.clock()))

    def finish(self):
        self.frame()
        self.actions[-1]['end']=self.frames[-1][0]

    def payload(self):
        return dict(source='macOS-guest-window',frames=self.frames,actions=self.actions)
