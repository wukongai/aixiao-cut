---
name: story-book-motion
version: "1.3.0"
author: aixiao-cut
display_name: 四幕绘本与代码动画
display_name_en: Illustrated Story in Four Scenes
description_zh: 按故事重画四幕、选择讲述者与语气。可选只保留画风、沿用角色或显式复用旧分镜。支持局部修改和个人风格。
description_en: Make four-scene vertical stories from pictures or original ink and comic artwork with editable narration, timing and presets.
description: 按全文选择合适的讲述者、语气和停顿，水墨按稿创作全新画面，心理漫画保留《一个句号》的主角重编分镜，明确要求才复用原片，支持换配音、微调色彩或动作、保存个人风格。也可将四句小故事、文稿或自带四张图做成带中文旁白、字幕、推拉运镜的竖屏连续插画绘本 MP4。用于第 03 关的绘本故事、水彩绘本、国风水墨、黑白心理漫画、换画风或局部改镜头。不适用于操作录屏、纯文字卡片、横版课件、真人剪辑或自动发布。
---

# 用四幕讲一个故事

[输入与输出约定](skill.contract.yaml) · [示范稿](examples/commute.txt) · [自测](tests/self-test.json)

## 先读故事，安排旁白

用户给一段故事就够了。用同一份四句原稿处理画面和配音，学员无需提供配音方案或选择模型。对 A 至 E 的每个新故事，先看[按故事配音](references/按故事配音.md)。WorkBuddy 加载 @references/按故事配音.md 。结合讲述者、听众、情绪转折及明确偏好选声，逐句设计如何说，换稿重做。只改画面就沿用原混音。

1. 已有用户指定的录音、混音或音色时优先尊重选择。否则由你读稿选声，填写与四句逐字匹配的 voice.json。调用前先预览。预览的 ready 仅表示动画分镜就绪，voice.status 为 needs_direction 时继续编排，不能当作出片完成。
2. 使用已有授权语音能力按方案合成。已配置本地合成器时用 `--voice-plan voice.json --voice-only --out speech`，听过四句后把 `--speech speech` 传给出片命令。其他授权语音工具生成四段文件后同时传 `--speech speech --voice-plan voice.json`。已有合格素材就不重复合成。
3. 逐句核对原词、音色是否稳定、情绪转折和结尾。缺合适的语音能力时说明缺项并保留配音方案。只有明确要求系统试音时才用 `--tts`，不默认克隆或付费。

## 先选画面做法

学员只需说「用 story-book-motion 的水墨画风，把下面的故事做成有声短片……」。宿主负责整理旁白、设计画面、绘制矢量图层、检查分镜、调用脚本及审片。禁止要求学员自己写 JSON、挑内部参数或准备代码。先判定用户想固定什么。

| 使用意图 | 保留 | 每次重做 |
|---|---|---|
| 只要画风 · style | 笔触、调色、字幕规范。水墨 D 默认 | 场景、道具、人物、事件和镜头 |
| 同一主角 · character | 画风和《一个句号》的女孩。漫画 E 默认 | 表情、姿势、构图、地点、转折和结局 |
| 沿用原分镜 · fixed | 旧版场景、动作顺序和整体节奏 | 文案、声音、可选点色和局部参数 |

D 和 E 都可切换三种方式。只说「用春水风格」按画风走，只说「用一个句号的女孩」按角色走。仅「照用原分镜」「按原样板换词」才指定 `--mode fixed`。新故事不会自动继承个人预设以外的素材。用户要重画同一角色的下一集，沿用该角色标识和外观。其他自有角色请走同参考四图方案。只有画风名称且无法判断四图还是动画时才先核实。

### 新故事的边界

- 每部新作品只在独立工程里创作。不得为某个新故事修改 Skill、添加剧情模板、按关键词分支或把具体画面存成个人预设。图层、符号、背景和动作都属于本次工程。
- 同一画风允许完全不同的题材。根据稿件决定地点、构图、细节、视觉隐喻和动作。需要提色时由你从本稿挑出对应字幕里的完整短词，写进故事 JSON 的 emphasis 列表。用户只改局部时，保留未提到的内容。
- 视频工厂先读取预览返回的 policy、lines 和 motion.briefs，由创作端补出本次 design，再交给同一个渲染入口。ready=false 表示还需创作，不能当成已完成。

### 进阶动画 · 按稿创作

WorkBuddy 在创作前加载 @references/创作指南.md ，通过本地终端执行下列命令。

1. 先读原文，保留关键事实与意思，按情节划为四段，写到本次新建的工作目录。四行文本、四段 DOCX 或含 lines 的 JSON 均可。长稿需改写时先核对。只读运行第一条命令。只给文案时返回 ready=false 和创作简报，由你直接接着完成下一步。
2. **打开[分镜创作指南](references/创作指南.md)，独立创作新画面。** 分清哪些元素需要在各幕延续，每幕选择一个动作改变故事。通过路径、形状、符号实例、演员动作和分层关键帧实现。可用宿主已获授权的出图能力逐幕生成原创背景并附 `--pictures`。没有出图能力就用矢量绘制。超出画面能力、无法保留事实或需要另付费时说明并暂停。
3. 由你写好 design.json，执行第二条预览。核对 ready、四句、画面叙述、人物和素材。原句与 line 逐字对应，拒绝拿旧图层换旁白。明确要求用给定故事出片且内容吻合就继续执行第三条。预览无需写入媒体。缺少分镜时继续创作或修正，禁止静默回退到旧样板。
4. 使用前面选定的旁白。配乐可省略，有授权配乐时加 `--music music.wav`。核对 illustrations 中四张无字幕画及实际有声视频，检查人物、动作、构图、音量和下文验收项。交付可播放的 story.mp4 与工程路径。

```bash
python3 scripts/run_story.py --story story.txt --style 春水
python3 scripts/run_story.py --story story.txt --style 春水 --design design.json
python3 scripts/run_story.py --story story.txt --style 春水 --design design.json --speech speech --out film --render
```

### 复用旧版分镜

仅明确要求时使用 [春水原稿](examples/spring.json) 或 [一个句号原稿](examples/period.json) 配合匹配的授权混音。换稿就提供新旁白。旧项目续改沿用原动作。个人预设复用颜色、纸纹和动作节奏，新稿重新选声。即使预设来自固定样板，新稿仍按画风默认方式重画。需要旧情节请显式选 fixed。

```bash
python3 scripts/run_story.py --story examples/spring.json --style 春水 --mode fixed --mix original.wav
python3 scripts/run_story.py --story examples/period.json --style 一个句号 --mode fixed --mix original.wav
```

### 四图插画 · A / B / C

1. **确定四幕。** 用户给一段文案时，保留原意和关键事实，整理成四句，每句独占一行。直接读取 UTF-8 文本或四段 DOCX。长文先按指定章节提取并请用户看四句。原文、已有素材和历史工程保留，只在用户选择的工作目录中新建输出。操作录屏交给教学录屏流程，纯文字走 text-motion-card，课件走 ppt-motion-course。需求中途换成发布时，停止并保留当前工程，另行交接。
2. **选风格与画面。** A 用暖灯映衬深蓝水彩夜景，B 用水墨留白和青黛远景，C 用网点、轮廓线和朱红线索。按故事改场景。锁定发型、衣着、主色和随身物品，用第一张图作参考，让后面三幕改变动作和景别。按 01 到 04 读取 PNG、JPEG 或 WebP 自带图。换成另一种画风时，先准备该风格的四张画，切换模板会改变运镜与字幕，旧图本身不会自动重绘。
3. **先预览。** 在本 Skill 根目录运行下方第一条命令，路径替换为本次文件。预览默认只读。根据缺图清单和每幕的 prompt 使用宿主已授权的出图能力。先核对主角，后三张附同一张参考图。没有出图工具就交付分镜与生图提示，等用户提供图片。任何付费生图先取得明确授权，每幕选用不同画面。
4. **确认四张图和旁白顺序** 后才执行 `--render`。使用已选的四段旁白与授权背景音乐。按实际语音时长切幕，普通稿按短句长度分配幕内字幕。逐句精确对齐时使用带时间点的稿件和对应混音。
5. **验收。** 打开 story.mp4，逐幕看是否跳帧、裁脸、错字或有水印，听旁白是否配对、配乐是否盖住人声。核对 qa-manifest.json 的实测字体、字幕边界、音画时长和素材摘要。确认后告诉用户成片和工程位置。脚本不会上传作品。

```bash
python3 scripts/run_story.py --story story.txt --style A --pictures pictures
python3 scripts/run_story.py --story story.txt --style A --pictures pictures --speech speech --music music.wav --out demo-b --render
```

录音目录同样按 01 到 04 命名，支持 WAV、MP3、AIFF、M4A 和 FLAC。已核对的全片混音用 `--mix mix.wav` 替换录音和音乐两个参数，配合 [带时间的示例](examples/timed.json) 的格式。cuts 以秒为单位，由首尾时刻和三次换幕点组成。cues 每条依次是起点、终点、字幕、需提色的词。最后一项可留空。

## 只改说到的地方

### 动画微调和个人风格

- 「纸张粗一点、第三幕慢一点」可直接传 `--direction '宣纸粗一点，第三幕慢一点'`。其他口语由宿主逐项映射，比如只改第三幕点缀色用 `--edit '3.accent=#2385A4'`。支持全片或单幕、重复传参。paper 可选 xuan 原宣纸、rough 粗纤维、warm 暖纸，仅 D 可调。speed 用 0.5 到 2，改变幕内动作进度曲线并保持切点和首尾。size 用 42 到 80 或 0 自适应。改色后复看对比度。未识别的改动先澄清。
- 只改某一幕画面时，复制原稿 design，仅替换对应帧的图层与动作，传给 `--from-project film --design revised.json`，未改幕的符号也要保持。换新稿时重新创作。
- 「换旁白」按新要求重做配音方案，用 `--voice-plan voice.json` 或 `--speech 新录音目录`，保持原分镜、音乐和字幕时刻。差距过大先重录，整轨混音需重新提供分轨。只改画面则继承原混音。换整套动画用 `--style`，恢复原片用 `--reset`，另存保留旧版。
- 「存成我的青舟」在渲染命令附加 `--save-preset 青舟`。将生成的 presets/青舟.json 路径交给用户。下次在用户指定的工程中按名字取文件，重名先确认。预设复用画风、主角标识和动作参数。旧音色名仅供参考，明确沿用时才指定。用新故事、从头选动作，不带旧稿、路径或音视频。视频工厂也可复用同一 `--preset` 接口。

```bash
python3 scripts/run_story.py --from-project film --direction '把点缀色改成湖蓝，宣纸粗一点，第三幕慢一点' --save-preset 青舟 --out boat-v2 --render
python3 scripts/run_story.py --story next.txt --preset boat-v2/presets/青舟.json --design next-design.json --speech next-speech --out next --render
```

### 插画微调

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

Python 3.9+，本地 FFmpeg、ffprobe、Python Playwright 及配套 Chromium 和中文字体。D/E 从同一个 Canvas 时间轴逐帧编码。A/B/C 另需 HyperFrames CLI。使用已安装的可执行文件，必要时传 `--hyperframes` 指定位置。执行前检查可用性，缺少依赖时说明缺项。不要自行联网安装。先在独立目录查看示例，使用本机可读的路径。

- 缺图、文件重名、重复四图、音频缺失、字幕与原稿不符或时间重叠时，指出序号或具体原因，补齐后重试。预览阶段只输出 JSON。
- 生成新目录的可编辑工程、四幕清单、混音、可编辑参数、SRT 和 MP4。字幕上留 15%、下留 22%、右留 15%。缺中文字形、越界、解码失败或音画偏差过大时停止。部分成功只保留诊断文件，缺少通过记录时不能交片。
- 自测清单在 `tests/self-test.json`，检查模板、读稿、局部调整、时间轴和安全区。复用素材须另做真实出片和人工审看。
