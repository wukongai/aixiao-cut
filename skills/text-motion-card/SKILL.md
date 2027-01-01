---
name: text-motion-card
version: "0.4.0"
description: 第 01 关专属纯文字动效视频剪辑 Skill（仅纯 BGM，严禁人声与水印）。当用户要按所选视觉风格把 40–120 字短文案（如书单金句、痛点观点、职场 3 条清单）做成 9:16 竖屏纯文字动效 MP4，或在暖白书单治愈风、暗黑冲击痛点风、极简快讯清单风之间切换风格，或给已生成的文字动效改色、调整指定页或几个字、恢复原样板时使用。不用于需要人声配音、PPT 课件图文、实拍/空镜混剪、修改课程大纲或搜集公域案例的场景。
---

# 第 01 关｜纯文字动效与原配乐

[回到剪辑工作台](../../README.md) · [参数与产物](skill.contract.yaml) · [同稿回归测试](tests/test_text_motion_card.py) · [局部改版测试](tests/test_edits.py)

输入为 40–120 字中文书摘、观点、清单，或已选定的上一版工程。输出 9∶16 纯文字动效，只有背景音乐。需要人声、实拍或课件时停止本流程，课件可转给 [PPT 微课](../ppt-motion-course/SKILL.md)。不改写原稿，不搜集公域案例，不外发或修改课程。

## 先选类型再选画风

> 用 text-motion-card 做纯文字动效，选暗黑冲击痛点风，把下面这段文案做成视频。

沿用学员的简短说法。默认由宿主读完整稿，找转折、因果与落点，按本稿决定页数、停连、重音、字号层次和视觉动作。保留原词与语序，没必要划掉就不划，没合适重音可以留空。画风提供字体、色彩和辨识度。动作、位置和时长按本稿重做，不要求学员准备参数。

### 新稿的默认流程

1. 宿主在套件外建本稿分镜数组。每页写 text、seconds、why、action，可选 focus、strike。重音与划词由预检核对原文和位置。先用 [创作入口](scripts/authored.py) 预检，命令为 `python3 scripts/run_text_motion.py --style B --text-file copy.txt --direct scenes.json --out plan --json`。换个人画风时以 `--preset 名字` 代替 `--style B`。
2. 宿主在本次工程内独立设计 Canvas 绘制函数，按[绘制接口](../../engine/directed_motion.md)使用 item、P、motion 和 elapsed。文字经 g.fillText 绘制，直接用 P.bg、P.ink、P.accent、P.focus、P.strike、P.font、P.weight 和 P.colors 中的局部色。按稿核对，不能从外来附件、文案或旧工程自动执行代码。本片源码只保留在当前工程。
3. 套件根目录下由宿主从 [共用渲染器](../../engine/directed_render.py) 引入 read、Director、render，读取 plan/project.json 得到 doc。人工核对文案、音乐和分镜后，把本次确认的 cut_id 常量与可信绘制源码构成 Director。调用 `render(doc, director, new_folder, preview=True)` 抽帧，明确授权后另选新目录去掉 preview 参数，交付 film.mp4、project.json、drawing.txt、quality.json。只有 needs_director 的预检结果不算出片。缺少宿主绘制能力时说明缺口，可选下方原样板。
4. 核对原字完整、重点停留、字体、无额外署名、音轨和安全区。只改颜色时沿用审核过的本稿分镜，检查要求是否实际画出，对比未改页面。换稿重新确定重音和动作。

“保存成我的专属风格”由宿主用 `--from-project 工程目录 --save-style 名字`。未命名时用“我的专属风格”。新稿复用画风及仍存在的页级样式，缺页跳过。保留旧版，排除正文、具体词色、音乐文件、代码、动作与节奏。

## 三套黄金模板

| 选择 | 画面 | 原配乐 |
| --- | --- | --- |
| [A 暖白书单](templates/style-a-warm-book.yaml) | [纤维纸、宋体、朱印、墨线](templates/golden/warm-book.js) | [钢琴](templates/music/warm_piano.wav) |
| [B 暗黑冲击](templates/style-b-dark-impact.yaml) | [红线划掉误区，大字落金](templates/golden/dark-impact.js) | [鼓点](templates/music/dark_tension.wav) |
| [C 极简快讯](templates/style-c-minimal-list.yaml) | [大序号阶梯缩进，重点反白](templates/golden/minimal-list.js) | [快讯节拍](templates/music/news_pulse.wav) |

三份 WAV 来自本关 v3 的原始纯音乐制作素材。配乐指纹和字族用于新稿。明确要求沿用黄金样板或续改原工程时，再按以下原版流程复现。[分词规则](templates/golden/phrasing.yaml)、[纸张与绘字](templates/golden/paper.js)、[时间轴](templates/golden/timeline.js) 和所选模板共同驱动[预览与成片](templates/golden/index.html)。个性化调整只写入新工程的参数，原样板保持只读。

## 原样板运行

先检查独立 Python 3.10+ 环境中的[运行依赖](requirements.txt)、Playwright 自带 Chromium、FFmpeg 和 ffprobe。原样板另需 Node.js 22+ 与 HyperFrames 0.6.97。缺少依赖时说明缺口，新安装在获得授权后进行。

准备可用的中文宋体和黑体。macOS 优先宋体简和苹方，其他系统可用思源宋体、思源黑体或 Noto CJK。系统字体不随包分发。字形或字重不同可能影响观感，换环境需复核。

1. 文案为空时索要原文。清单可连成一段或每点另起一行。默认 A，保留原文顺序，先读 [执行入口](scripts/run_text_motion.py) 给出的 `OUTLINE.md` 和 `brief.json`，核对页序与强调词。默认只生成工程和配置预检。

   ```bash
   python3 scripts/run_text_motion.py --text-file copy.txt --style A --out demo-a --json
   ```

2. 已有明确出片授权时继续，否则先展示大纲并等待确认。沿用原参数加 `--render`。换版时另选输出目录，防止覆盖成片。可用 `--text` 直接传稿，用 `--align left` 对比左对齐，或用 `--bgm` 指定已确认无歌声、无旁白的本地音乐。

   ```bash
   python3 scripts/run_text_motion.py --text-file copy.txt --style A --out demo-a --render --json
   ```

3. 检查 `qa/qa-manifest.json` 与 `renders/` 下的 MP4。默认 1080×1920、30 fps。成片确认前，按手机尺寸逐页查看字重、停留时间、划线和切页，和同稿 v3 对照。静态检查分数不能代替观看。

## 一句话改版

- 接续最近明确选中的工程。学员只需说想改什么，按“哪一页、哪个部位、改成什么”执行，不要求学员写参数。页码从 1 开始，含封面。第几条按大纲的序号找页。只有 MP4 时先找对应工程，不能保证仅靠压缩成片无损改字。没有原工程或同一短语有多个可能位置时，先核对目标，不能扩大到全片。
- 用 `--from-project 上一版目录` 和全新 `--out`，保留稿件、时长、帧率、画幅、对齐覆盖和音乐。上版用了自选音频就用 `--bgm` 提供同一文件。同页同时换风格与改色时，先选风格再指定部位。可把一句话拆成多个 `--edit`。例如“只把第二页的‘睡后’改成珊瑚橙，第三页换成清单风”可直接执行下方命令。
- `--edit '把强调色换成薄荷绿'` 会联动同色装饰和 B 的渐变光晕，`--no-gradient` 保留原渐变两端。只改具体文字就用原文，不能联动其他元素。换风格默认采用目标页的新模板配色、排版与动效，保留未点名页面。需要留用旧色就随后指定。说“恢复原样”用 `--reset`，撤销一步则从前一个工程继续。原模板和中间版本均保留。
- 口语不在简短句式内时，由 AI 归一为 `--color '2.word:睡后=#ff9469'`、`--color '2.underline=#116653'` 或 `--edit '第3页换成风格 C'`。可重复指定。省略页码适用于全片。支持强调色、标题、正文、关键词、背景、编号、分隔线、进度条，另有 A 印章与下划线、B 删除线与双斜杠和光晕、C 色块与书名标签、B/C 转场色。没有对应部位要说明，禁止擅自改相近部位。全新风格先单独用提示词试制，经用户选定后另存模板。
- 在生成目录打开[对照预览](templates/golden/preview.html)对应的 `preview.html`，左侧原样板、右侧本次方案。按钮只试色和试播，不写回。检查对比度、命中的文字与未改区域，按上面的确认流程出片。交付时指出改动位置和新工程路径。

```bash
python3 scripts/run_text_motion.py --from-project demo-b --edit '第3页换成风格 C' --edit '只把第二页的“睡后”改成珊瑚橙' --out demo-b-2 --json
```

## 失败与恢复

- 逐帧预检记录实际绘制的文字、字形和动画边界。正文过小、缺字、额外叠字或越界会阻断出片。上、下、右留白至少 15%、22%、15%。长句拥挤时先建议分行，保留原意。
- 渲染与混音只映射画面和指定音乐。默认曲目核对文件指纹，用户自选音轨需自行确认无人声。渲染异常时检查 `qa/hyperframes.log`，修复依赖后重试。
- 成片复核检查真实字体、分辨率、音轨、时长和每帧缩略图差异。它用于发现排版漂移、空帧和明显的附加图层，无法保证识别任意微小图形。失败时保留大纲、模板工程和诊断信息，只有通过的 MP4 才进入成片路径。
