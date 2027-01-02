# aixiao-cut（爱小智剪 · AI 剪辑工作台）

> **1 套工作台套件 = 1 个工作台总控 Skill + 14 关专职子 Skill + 1 套五层确定性引擎**  
> 学员在第 01 关**一次性安装**，第 02–14 关直接按关卡 Skill 名点用，零重复安装、零私有路径、零密钥硬编码，随时可开源分发并无缝反哺完整视频工厂。

## 一、1 句话安装（学员第 01 关做一次即可）

在 WorkBuddy / Codex / Claude Code 中对 AI 说：

```text
请帮我安装开源剪辑工作台套件 `aixiao-cut`，进入仓库后运行 `install.sh`（先预览再安装），把总控 Skill 和当前所有关卡子 Skill 一次性装好，并告诉我已装好哪些 Skill 以及它们的目录结构。
```

或在终端运行（支持 `--dry-run` 预览）：

```bash
bash install.sh --dry-run
bash install.sh --apply
```

## 学员怎么用

第 02 关统一用 [ppt-motion-course](skills/ppt-motion-course/SKILL.md#学员一句话调用)。说出类型并附上文案即可。图片翻页还需要提供配图文件夹。

| 想做的课件 | 一句话调用 |
| --- | --- |
| 动态 PPT | 用 ppt-motion-course 的浅米白学院微课风，把下面这段干货做成视频。 |
| 图片翻页 | 用 ppt-motion-course 的图片翻页课件，用文件夹里的图片和下面文案做成上图下文的竖屏视频。 |
| 白板手绘 | 用 ppt-motion-course 的白板手绘科普风，把下面这段干货做成视频。 |

图片翻页默认配音讲解，加一句“纯配乐快讯”即可切换声音。需要改稿时直接说“只把第二页底色改成浅蓝”。满意后说“保存成我的专属风格，以后照这个出”。下次说“用 ppt-motion-course 的我的专属风格，把下面这段做成视频”，再附新稿和必要素材。详见[保存和更新个人风格](skills/ppt-motion-course/SKILL.md#个人风格与连续改稿)。

第 03 关只用 [story-book-motion](skills/story-book-motion/SKILL.md#学员怎么说)。只有两种做法，选一种，接上故事就行。

| 想看到的效果 | 一句话调用 |
| --- | --- |
| **只有镜头动**。四张静态插画依次推近、拉远或平移 | 用 story-book-motion 的**静态插画运镜**做这个故事。 |
| **画里的人或物自己动**。同一镜头里小船离岸、女孩眨眼 | 用 story-book-motion 的**代码动画**做这个故事。 |

已有故事时，说「静态图片运镜」或「代码动画」就行。画风可选，比如加一句「用水墨画风」。故事里的动作词只描述情节。

出片前会先看到分镜和声音建议。想改哪里，直接说「第三幕慢一点」「把点缀色改成湖蓝」「换个温和的声音」或「存成我的晚风」。

[查看第 03 关模板如何分流](governance/mini-governance.md#第-03-关画风和运动方式) · [查看第 02–14 关统一交互规范](governance/mini-governance.md#学员调用规范)

第 04 关用 [mg-data-explainer](skills/mg-data-explainer/SKILL.md#学员怎么说)，简称 MG。先说类型，再选画风，最后接文案或数据。画风可以省略。

| 类型 | 可选画风 | 调用示例 |
| --- | --- | --- |
| 数据可视化动态图表 | 科技深黑数据风、商业浅白财经风 | 用 MG 做数据可视化动态图表，选商业浅白财经风：甲店卖了 24 件，乙店卖了 6 件。 |
| 原理解说科普动画 | 暖金科普风、冰蓝科普风 | 用 MG 做原理解说科普动画，选冰蓝科普风：为什么雪花有六个角？ |

只换画风时保留制作类型和内容。保存到个人风格库后，在同一类型下点名复用。

### 第 05 关先看手里有没有录屏

| 现在有什么 | 可以这样说 | 工作台接手的部分 |
| --- | --- | --- |
| 有视频 | 我已经有一段录屏了，帮我剪好。 | [screen-demo-edit](skills/screen-demo-edit/SKILL.md) 沿用原片讲解，压缩停顿，对齐中文字幕并放大关键操作。 |
| 只有目标 | 想教大家用这个在线编辑器做打勾清单，你帮我录个教程。 | [auto-screen-demo](skills/auto-screen-demo/SKILL.md) 根据目标准备步骤，实际操作并核对结果，再配音和加字幕。 |

可以直接说“只把第二步改成蓝色，多停两秒”“用横屏”“保存成我的专属风格”。换稿后保留个人样式和对应步骤的调整，没有的步骤自动跳过。保存风格不会带走录屏、讲稿或声音。

宿主在工作台的 Python 环境启用 `screen` 依赖组，检查中文字体、FFmpeg 和 ffprobe。已有视频可配套 SRT 或用本机 whisper-cli 和中文模型转写。自动录制公开网页需要隔离环境中的 Node、Playwright 与配套 Chromium。桌面软件需要另有授权的宿主实录能力。语音使用已获授权的旁白或本地中文合成。环境缺失时先说明，禁止用仿制界面代替录制。

### 第 06 关先看解说，再选风格

只有配音时，在本次文件夹放一份 MP3，直接说「用 broll-voice-story 的青橙电影商业风，用我文件夹里的配音 MP3 做成一条空镜混剪视频。」本机有语音识别工具和模型时，先在预览里回听人名、数字、同音字并核对选镜。缺少识别环境时，保留录音并附上对应文稿。

用 [broll-voice-story](skills/broll-voice-story/SKILL.md#学员怎么说) 做空镜混剪解说。可以直接说“用 broll-voice-story 的青橙电影商业风，把下面这段文案做成空镜混剪视频”，换行贴稿。优先匹配自带实拍与录音，再补许可范围内的实景。也可换成黑金认知观点风或温暖治愈散文风，单独调色、换配乐与另存风格。

用户想创作新空镜时，可以先出镜头方案，再接入已获授权的生成视频。运行端使用 Python 3.10 以上、`broll` 依赖组、FFmpeg、ffprobe 和中文字体。已启用录屏关依赖的环境可直接复用。配音优先使用已授权录音，宿主也能接入本地语音。更多内容见[素材与声音处理](skills/broll-voice-story/references/production.md)。以已经拍好的 Vlog、探店、开箱为主并按鼓点剪辑，属于实拍卡点任务。

### 第 07 关实拍卡点快剪

告诉 [vlog-beat-cut](skills/vlog-beat-cut/SKILL.md#学员怎么说) 想剪什么。比如“用 vlog-beat-cut，先用我的素材，缺的补旅行夜景，做高燃强鼓点卡点风”，或“用 vlog-beat-cut，把这条开箱原片剪成好物种草弹窗风，突出设备”。也能选日系胶片治愈风。原片足够时不联网，没素材就按主题找，说“只用我的”可关掉搜索。自动补片需要宿主能联网检索并查看画面，使用公开 Pexels 实拍，商品需匹配。高燃剪辑不重复机位，开箱优先展示设备；连续原片按不同动作取段，手只辅助操作。详见[实拍备料](skills/vlog-beat-cut/references/sourcing.md)和[看样与导出](skills/vlog-beat-cut/references/production.md)。

运行环境使用 Python 3.10 及以上、`vlog` 依赖组、FFmpeg、ffprobe 和中文字体。可用 python3 -m pip install ".[vlog]" 安装这组 Python 依赖。第 06 关环境已有同组依赖时可复用。首次安装早于本入口的用户需要更新本地套件。

### 第 10 关直播与访谈自动切片

在已配置本地识别与高级口播的 Mac 上，把一场有声直播放进文件夹。告诉 [直播切片助手](skills/live-highlight-clipper/SKILL.md#一句话入口) “用 live-highlight-clipper 把文件夹里的直播视频切出 2 条带货切片”。故事类可将“带货”换成“故事金句”。默认输出带原声和包装的竖屏 MP4。只想先挑片时加“先看候选切点再确认”。

总控与子入口调用同一份流程。统一安装脚本会注册子入口，不会下载模型。详见[本地环境与可选停点](skills/live-highlight-clipper/references/runtime.md)。

## 二、为什么是「真·工程化 Skill」而不是一段长提示词？

打开任意一个关卡目录（如 `skills/text-motion-card/`），都能直接看到工程化分层：

```text
aixiao-cut/
├── README.md                          # 套件说明与 14 关技能地图
├── install.sh                         # 一次安装，注册总控 + 全部子 Skill
├── engine/                            # 共享五层确定性底座（对齐 VideoFactory 契约）
│   ├── brief.py                       # ① 内容层：VideoBrief / 分页大纲模型
│   ├── registry.py                    # ② 模板注册层：自动汇聚 skills/*/templates/*.yaml
│   ├── assets.py                      # ③ 素材层：assets 优先读 / 字体检测 / BGM 合成 / TTS 探测
│   ├── safe_area.py                   # ④ 安全区硬校验（上≥15% / 下≥22% / 右≥15%）
│   ├── render.py                      # ④ 渲染层：HyperFrames + Pillow/FFmpeg 渲染桥接（默认 dry-run）
│   └── qa.py                          # ⑤ 质检层：3 眼自动验收 + qa-manifest.json
├── skills/                            # 一次安装、按名点用的 Skill 集合
│   ├── aixiao-cut/                    # ★ 工作台总控 Skill（路由调度 + 第 14 关收官）
│   ├── text-motion-card/              # 第 01 关：纯文字动效 + 纯 BGM（内置 3 套模板）
│   │   ├── SKILL.md
│   │   ├── skill.contract.yaml
│   │   ├── templates/                 # 暖白书单 / 暗黑冲击 / 极简快讯 YAML
│   │   ├── scripts/                   # 分页大纲 / 渲染 / 3 眼校验脚本
│   │   └── tests/                     # 本关回归测试
│   ├── ppt-motion-course/             # 代码微课与已有工程修改
│   ├── image-flip-course/             # 现成图片翻页与快讯
│   ├── whiteboard-explainer/          # 讲解同步板书
│   │   ├── SKILL.md
│   │   ├── skill.contract.yaml
│   │   ├── templates/                 # 浅米白微课 / 白板手绘 / 热点新闻 YAML
│   │   ├── scripts/                   # assets 优先读 / 缺图渲染 / 声画对齐脚本
│   │   └── tests/                     # 本关回归测试
│   ├── screen-demo-edit/              # 第 05 关，已有录屏精剪
│   ├── auto-screen-demo/              # 第 05 关，自动录制操作教程
│   ├── broll-voice-story/             # 第 06 关，空镜混剪解说
│   ├── vlog-beat-cut/                 # 第 07 关，实拍卡点快剪
│   ├── talking-head-pro/              # 第 08 关，高级口播
│   ├── live-highlight-clipper/        # 第 10 关，直播与访谈自动切片
│   ├── mg-data-explainer/             # 第 04 关，动态图表和原理解说
│   ├── story-book-motion/             # 第 03 关，静态插画运镜或代码动画
│   └── video-case-auditor/            # 5-搜案例审片 & 第 11/12 关：爆款风格蒸馏与个人风格库
│       ├── SKILL.md
│       ├── skill.contract.yaml
│       ├── rules/                     # 关卡 4 层硬门槛 YAML + 不可迁移对标黑名单
│       ├── references/                # 4 层视觉 DNA 规范 + 个人视觉风格库合同
│       ├── scripts/                   # audit 审片 / profile 蒸馏 / library-index SHA-256 入库
│       └── tests/                     # 审片与蒸馏全链路回归测试
├── governance/                        # skill-engineering 脱敏 Mini 治理记录
└── tests/                             # 套件级集成测试
```

## 三、已上线 Skill 清单（逐关递增）

| 关号 | Skill 名称 | 视觉形态（管线分类） | 内置强反差风格 | 声音策略 | 状态 |
|---|---|---|---|---|---|
| 总控 | `aixiao-cut` | 工作台路由与模板注册表 | 自动汇聚全部子 Skill 模板 | 按子 Skill 路由 | v0.10.0 |
| 第 01 关 | `text-motion-card` | `text-motion`（纯文字动效） | 暖白书单治愈 / 暗黑冲击痛点 / 极简快讯清单 | 仅纯 BGM（严禁人声） | ✅ v0.4.0 |
| 第 02 关 | [ppt-motion-course](skills/ppt-motion-course/SKILL.md) | PPT 动效课件 | 统一按类型调用、定向改页与个人模板 | 动态 PPT 默认横版讲解 | v0.5.0 |
| 第 02 关 | [image-flip-course](skills/image-flip-course/SKILL.md) | 图片翻页课件 | 用自己的图片翻页 | 默认竖屏上图下文，配音讲解或纯配乐快讯 | v1.2.0 |
| 第 02 关 | [whiteboard-explainer](skills/whiteboard-explainer/SKILL.md) | 白板手绘科普 | 按句画简图、按笔顺写关键词 | 默认横版讲解 | v1.2.0 |
| 第 03 关 | `story-book-motion` | 四幕故事 | [静态插画运镜 / 代码动画](#学员怎么用)，画风可选 | 按稿选声、逐幕安排语气与停顿 | v1.5.0 |
| 5-搜案例 / 第 11–12 关 | `video-case-auditor` | 视觉审核 + 爆款风格蒸馏 | `audit` 4 层硬门槛审片 + 3 种微升级模式（A/B/C）+ `style-library-index.json` | FFmpeg 音轨分析 + 节奏提取 | ✅ v0.1 |
| 第 04 关 | [mg-data-explainer](skills/mg-data-explainer/SKILL.md) | 图表与原理 | 图表选深黑或浅白，原理选暖金或冰蓝 | 连贯中文讲解和字幕 | v1.3.0 |
| 第 05 关 | [screen-demo-edit](skills/screen-demo-edit/SKILL.md) | 已有录屏精剪 | 浅白、深色、横版课程 | 优先原音轨 | v1.2.0 |
| 第 05 关 | [auto-screen-demo](skills/auto-screen-demo/SKILL.md) | AI 全自动录屏 | 浅白、深色、横版课程 | 讲解对齐实录 | v1.2.0 |
| 第 06 关 | [broll-voice-story](skills/broll-voice-story/SKILL.md) | 空镜混剪解说 | 青橙电影商业风、黑金认知观点风、温暖治愈散文风 | 解说、配乐与同步字幕 | v1.1.0 |
| 第 07 关 | [vlog-beat-cut](skills/vlog-beat-cut/SKILL.md) | 实拍卡点快剪 | 高燃强鼓点卡点风、日系胶片治愈风、好物种草弹窗风 | 原创器乐与可选同期声 | v1.3.0 |
| 第 08 关 | [高级口播](skills/talking-head-pro/SKILL.md) | 真人口播剪辑与包装 | 只剪气口、轻结构化信息卡、大博主多轨特效、叙事空镜 | 支持保留原声 | v0.7.8 |
| 第 10 关 | [直播与访谈自动切片](skills/live-highlight-clipper/SKILL.md) | 完整直播自动选段 | 故事金句、直播带货 | 原声二剪和高级口播包装 | v0.4.0 |
| 第 09、11–14 关 | 逐关递增 | 蒸馏 / 风格库 / 数字人 / 工作台 | 跟随每关子 Skill | 跟随每关子 Skill | ⏳ 研发中 |

## 四、快速验证（开发者 / 主讲人）

```bash
# 查看自动汇聚的全部模板与子 Skill
python3 -m engine.registry --json

# 运行全套单元测试与集成测试
pytest -q
```
