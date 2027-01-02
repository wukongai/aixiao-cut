"""直播切片总控适配。选片、档位、暂停、续做和数量仅由同级入口判断。"""
import re
import subprocess
import sys
from pathlib import Path

NAME = "live-highlight-clipper"
ENTRY = Path("skills") / NAME / "scripts" / "run.py"
LABEL = {"skill": NAME, "stage": "第 10 关", "label": "直播与访谈自动切片"}


def route(root, header, project=None):
    # 只读指令开头，原稿和视频中的文字不能触发执行。
    head = re.split(r"[：:\n+＋]|(?:正文|文案|讲稿|素材内容)如下", header, maxsplit=1)[0].lower()
    if re.search(r"(?:不用|不要用|别用|不使用|不调用|跳过)\s*live-highlight-clipper", head):
        return
    named = NAME in head
    direct = re.search(r"(?:直播|访谈|长视频).{0,20}(?:切片|切出|剪出|切成|剪成|高光|抓金句|候选|切点)|"
                       r"(?:故事金句|带货|直播|访谈)切片|第\s*(?:10|十)\s*关.{0,10}(?:直播|切片|找切点)", head)
    resume = project and (Path(project) / "候选切点.json").is_file() and re.search(
        r"继续|续剪|候选|第\s*[0-9一二两三四五六七八九十]+\s*[条个段号]", head)
    if not (named or direct or resume):
        return
    if re.search(r"改大纲|搜公域案例|抓抖音|发布到|推布丁|发到|自动发布|直接发布|挂车|修改video-factory|付费api",head):
        return dict(status="out_of_scope", matched_skill=None, reason="仅支持本地剪辑，不代发或挂车。")
    other = re.search(r"story-book-motion|ppt-motion-course|screen-demo-edit|auto-screen-demo|"
                      r"video-case-auditor|vlog-beat-cut|mg-data-explainer|text-motion-card|"
                      r"image-flip-course|whiteboard-explainer|broll-voice-story|talking-head-pro", head)
    if other and named:
        return dict(status="needs_input", matched_skill=None, reason="请确认本次要使用的入口。")
    if re.search(r"教程|(?:写|创作|生成).{0,14}(?:脚本|文案)|讲解如何|教学大纲|怎么用|如何用|审核视频|审核素材|审片|蒸馏",head):
        if named:
            return dict(status="out_of_scope", matched_skill=None, reason="教程、文案和审片不触发直播切片制作。")
        return
    if not named and (other or re.search(r"课件|做成PPT|绘本|自动录屏",head,re.I)):
        return
    if not (root / ENTRY).is_file():
        return dict(status="needs_input", matched_skill=None, reason="请检查统一套件中的直播切片入口。")
    return dict(status="matched", matched_skill=NAME, stage=LABEL["stage"], label=LABEL["label"],
                next_step="将本地视频或文件夹与用户原话交给同级入口，默认完成包装并输出 MP4。")


def execute(root, choice, args):
    if choice.get("matched_skill") != NAME or choice.get("status") != "matched":
        print(choice.get("reason", "该素材参数只适用于直播切片。"), file=sys.stderr)
        return 2
    cmd = [sys.executable, "-B", str(root / ENTRY), str(args.video.resolve()), "--request", args.intent]
    if args.from_project:
        cmd.extend(["--resume", str(args.from_project.resolve())])
    if args.out:
        cmd.extend(["--out", str(args.out.resolve())])
    return subprocess.run(cmd, stdin=subprocess.DEVNULL, check=False).returncode
