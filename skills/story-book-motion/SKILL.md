---
name: story-book-motion
version: "1.0.0"
author: aixiao-cut
display_name: 四幕插画绘本动效
display_name_en: Illustrated Story in Four Scenes
description_zh: 从四句故事和插画制作水彩、水墨或黑白漫画绘本，按旁白换幕，局部调整字幕与镜头。
description_en: Create a vertical illustrated story from four pictures with narrated cuts, timed captions and editable camera motion.
description: 将四句小故事、文稿或自带四张图做成带中文旁白、字幕、推拉运镜的竖屏连续插画绘本 MP4。用于第 03 关的绘本故事、水彩绘本、国风水墨、黑白心理漫画、换画风或局部改镜头。不适用于操作录屏、纯文字卡片、横版课件、真人剪辑或自动发布。
---

# 四张插画讲一个故事

[输入与输出约定](skill.contract.yaml) · [示范稿](examples/commute.txt) · [自测](tests/self-test.json)

## 先审分镜，再做成片

1. **确定四幕。** 用户给一段文案时，保留原意和关键事实，整理成四句，每句独占一行。直接读取 UTF-8 文本或四段 DOCX。长文先按指定章节提取并请用户看四句。原文、已有素材和历史工程保留，只在用户选择的工作目录中新建输出。操作录屏交给教学录屏流程，纯文字走 text-motion-card，课件走 ppt-motion-course。需求中途换成发布时，停止并保留当前工程，另行交接。
2. **选风格与画面。** A 用暖灯映衬深蓝水彩夜景，B 用水墨留白和青黛远景，C 用网点、轮廓线和朱红线索。按故事改场景。锁定发型、衣着、主色和随身物品，用第一张图作参考，让后面三幕改变动作和景别。按 01 到 04 读取 PNG、JPEG 或 WebP 自带图。换成另一种画风时，先准备该风格的四张画，切换模板会改变运镜与字幕，旧图本身不会自动重绘。
3. **先预览。** 在本 Skill 根目录运行下方第一条命令，路径替换为本次文件。预览默认只读。根据缺图清单和每幕的 prompt 使用宿主已授权的出图能力。先核对主角，后三张附同一张参考图。没有出图工具就交付分镜与生图提示，等用户提供图片。任何付费生图先取得明确授权，每幕选用不同画面。
4. **确认四张图和旁白顺序** 后才执行 `--render`。优先使用四段自有旁白录音和授权背景音乐。没有录音时用 macOS 本地语音或让宿主先离线合成四个音频文件。不要私自复制他人的声音。按实际语音时长切幕，普通稿按短句长度分配幕内字幕。逐句精确对齐时使用带时间点的稿件和对应混音。
5. **验收。** 打开 story.mp4，逐幕看是否跳帧、裁脸、错字或有水印，听旁白是否配对、配乐是否盖住人声。核对 qa-manifest.json 的实测字体、字幕边界、音画时长和素材摘要。确认后告诉用户成片和工程位置。脚本不会上传作品。

```bash
python3 scripts/run_story.py --story story.txt --style A --pictures pictures
python3 scripts/run_story.py --story story.txt --style A --pictures pictures --speech speech --music music.wav --out demo-b --render
```

录音目录同样按 01 到 04 命名，支持 WAV、MP3、AIFF、M4A 和 FLAC。macOS 上可用 `--tts Tingting` 替换 `--speech speech`。已核对的全片混音用 `--mix mix.wav` 替换录音和音乐两个参数，配合 [带时间的示例](examples/timed.json) 的格式。cuts 以秒为单位，由首尾时刻和三次换幕点组成。cues 每条依次是起点、终点、字幕、需提色的词。最后一项可留空。

## 只改说到的地方

把自然语言映射为下列参数，先复述改动和保留项。一个请求匹配多幕时问清目标。续改带上 `--from-project` 和已有工程目录。一套风格一个新目录。每次另存，确认后才加渲染开关。画面背景或配色需要重画时，先确认新图，保留原始图片。

- 只改第 3 幕的镜头幅度为一半，用 `--edit 3.speed=0.5`。改变推拉幅度，时间保持不变。
- 全片强调色改为墨绿，用 `--edit 'accent=#246B54'`。改普通字、底部渐变、字号分别用 ink、shade、size。可多次给出 edit，字号范围 42 到 80。长行自动收缩，仍越界就拆句。
- 第 2 幕改为水墨，用 `--edit 2.style=B --replace 2=ink.png`。只换图用 replace。整片水墨用 `--style B --pictures ink`。完整换稿用新输入，配合新音频。
- 恢复样板用 `--reset`。退回上版就以那一版为来源。续改默认继承其他分镜、声音、字幕和时间点。

```bash
python3 scripts/run_story.py --from-project demo-b --edit 3.speed=0.5 --out demo-b-v2 --render
python3 scripts/run_story.py --from-project demo-b-v2 --reset --out demo-b-restored --render
```

## 本地环境与失败处理

Python 3.9+，本地 FFmpeg、ffprobe、HyperFrames CLI、Python Playwright 及配套 Chromium 和中文字体。使用已安装的可执行文件，必要时传 `--hyperframes` 指定位置。执行前检查可用性，缺少依赖时说明缺项。不要自行联网安装。先在独立目录查看示例，使用本机可读的路径。

- 缺图、文件重名、重复四图、音频缺失、字幕与原稿不符或时间重叠时，指出序号或具体原因，补齐后重试。预览阶段只输出 JSON。
- 生成新目录的 HyperFrames 工程、四幕清单、混音、可编辑参数、SRT 和 MP4。字幕上留 15%、下留 22%、右留 15%。缺中文字形、越界、解码失败或音画偏差过大时停止。部分成功只保留诊断文件，缺少通过记录时不能交片。
- 自测清单在 `tests/self-test.json`，检查模板、读稿、局部调整、时间轴和安全区。复用素材须另做真实出片和人工审看。
