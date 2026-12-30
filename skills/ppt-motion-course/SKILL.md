---
name: ppt-motion-course
description: 第 02 关。将开营介绍、PPT 课程讲解、讲义、截图、录音或字幕做成横版讲解视频，支持手机竖版微课、白板手绘、图文快讯和对现有工程的一句话局部修改。适用于复刻开营三问、调整某页划线或配色、保留原声换风格和还原样板。纯文字音乐卡交给 text-motion-card。
---

# 第 02 关 · PPT 与图文动效

## 先识别用户要做的内容

- “用开营介绍做案例 1”直接采用 [开营三问分镜](examples/opening.json)。默认学院风 A、横版 1920×1080、30 fps。先看标题关键词划线，再看一句重点，最后按讲解依次点亮三张卡。底栏保留原课的章节比例。
- 其他 PPT、课程介绍和白板讲解默认 16:9。用 [通用示范](examples/three-steps.json) 的结构为新讲稿制作分镜。每页保留一个短标题，重音对应关键词，正文留给讲解和字幕。没有图就用模板排版。PPT 文件先按页导出图片，按页码排序，用 `--assets-dir` 或 `--slide-image 2=slide.png` 指定。图像等比完整显示。
- 用户指定“竖版、手机短视频”时加 `--aspect 9:16`。原来的学院微课和白板手绘都有专用的 [六镜插画分镜](examples/portrait.json)，自带竖版比例，分别用 A、B。该手绘字形与剧情仅供这条示范，换文案用通用页。旧的三套 9:16 YAML 与渲染方式仍可通过 `--classic --text` 使用。热点快讯 C 仍为 9:16 纯音乐。
- 已有工程要改色、改字、换图、换风格时，直接按下方“局部修改”操作，保留原文件。只在缺少必要输入、改动位置不明确或用户要求预览时停下来确认。

## 声音与字幕

1. 优先采用用户指定的讲解录音或成片的第一条音轨。传 `--voice` 即可。也可从素材目录读取唯一一条录音。已合成的音色与手机录音走同一流程，直接复用 AAC，只转码一次其他音频。无需训练、加载或分发克隆模型。输入成片自带的音乐会一同保留。
2. 如有 SRT，一起传入 `--srt`，分镜中的 cues 与字幕逐条对应。可只传录音与字幕生成通用分镜。只有录音和文案时按字数估计时间，明确告知需试听。要精准重现示范，使用配套 SRT。音画不匹配要先修正，不能用强制变速掩盖问题。
3. 普通学员只需提供文字或分镜。A/B 使用普通中文配音，逐句测时，讲解默认无额外音乐。支持本机普通话音色。首次需要联网合成时说明会把文字发往外部，取得许可后才安装 edge-tts 并传 `--tts edge`。本地音色不可用时可直接导入录音。没有音轨就不交付声称有讲解的 MP4。
4. 进度条默认为圆点，可通过 `--avatar` 导入用户自有头像。音轨、头像、生成项目只保存在本地输出目录。公开套件仅包含文字分镜、代码和模板。

## 制作与验收

从当前 Skill 目录运行。需要完整 aixiao-cut 套件、FFmpeg、ffprobe、中文字体与 Playwright 自带的 Chromium。第 01 关已装的依赖可复用。首次缺依赖时运行以下命令。

```bash
python3 -m pip install -r requirements.txt
python3 -m playwright install chromium
```

每次使用新的输出目录。草案首次出片请沿用原分镜、录音、字幕及所有修改参数，加上 --render。已有成片后可直接使用 --from-project。先生成分镜和素材清单，检查 OUTLINE.md 及 MISSING_IMAGE_PROMPTS.md。用户已确认样板或明确授权出片时继续渲染。以下示例中的录音和字幕由使用者提供。只用普通配音时省略两项。

```bash
python3 scripts/run_ppt_course.py --storyboard examples/opening.json --out draft
python3 scripts/run_ppt_course.py --storyboard examples/opening.json --voice opening.m4a --srt opening.srt --out lesson --render
python3 scripts/run_ppt_course.py --text-file talk.txt --title "我的第一课" --out mine --render
python3 scripts/run_ppt_course.py --storyboard examples/portrait.json --style B --out portrait --render
```

- 分镜 JSON 中 cue 是从 1 开始的字幕序号。cover 用于片头，focus 用于一句重点，accent 是标题中需要划线的原词。cards 包含 1 至 3 个 items，按 cue 和可选的 delay 秒数点亮。track 与 track_duration 仅用于保留完整课程的章节条。新课可省略这两项。
- `--scale 0.5` 可用于快速预览。最终默认全分辨率。检查 index.html、subtitles.srt、renders/ 下的成片和 qa/qa-manifest.json。核对清晰度、字幕位置、卡片出现时点和听感。自动检查覆盖字体可用性、DOM 布局、尺寸、帧数和封装前后音轨。原六镜画布需另行抽帧看插画和字幕。
- 发布前只提供用户指定的成片。不要上传工程文件、源录音、头像或本地路径。外部发布与推送须有明确授权。

## 局部修改

```bash
python3 scripts/run_ppt_course.py --from-project lesson --edit "只把第二页下划线改成蓝色" --out blue --render
python3 scripts/run_ppt_course.py --from-project blue --edit "只把第三页换成白板手绘风" --out board --render
python3 scripts/run_ppt_course.py --from-project board --reset --out restored --render
```

- 每条指令限定单一变化，多处修改重复传 `--edit`。保留当前分镜与配音。命令行支持常用中文指令。自由表达由 Agent 确认作用页与部件，转为 `2.line=#2563DB`、`3.edge=#09876A`、`2.style=B`、`2.title=新的标题` 等精确参数。全局使用 all。原六镜白板只有第 2、5 页有真正的标题下划线，学院插画没有。指定不存在的元素时说明原因，避免误改其他装饰。换图用 `--slide-image`。全片换比例用 `--aspect`。
- 可选字段为 accent 强调色、line 划线、edge 卡片框、bg 背景、ink 主文字、sub 字幕、style 风格、title 标题、lead 引导句、accentText 标题强调词。换标题时若强调词改变，一起指定新词。更细的卡片文案和时间修改，复制原分镜到新文件再改目标字段，保留原音轨与时间码。多次修改的输入使用上次输出目录。
- 检查未修改页的 clips 摘要、音轨摘要和字幕。恢复单页用“恢复第二页原样”，还原全部局部修改用 `--reset`。切换画幅请显式传入对应比例。禁止覆盖原工程或更改内置样板。

## 维护入口

[横版与竖版模板](templates/golden/lesson.html) · [执行脚本](scripts/run_ppt_course.py) · [接口契约](skill.contract.yaml) · [原版回归测试](tests/test_ppt_motion_course.py) · [讲解回归测试](tests/test_lecture.py)
