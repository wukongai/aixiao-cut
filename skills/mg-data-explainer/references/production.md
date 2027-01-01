# 制作约定

[返回学员入口](../SKILL.md#学员怎么说)

## 先确定制作类型

`--list-types` 从每份模板的 `scene_type` 读取所属类型。总控和子入口各自可独立运行，路由脚本和目录一致性由套件测试校验。

- `chart` 新稿用[逐稿图表](../../../engine/directed_motion.md)核对数据表和数值。默认科技深黑数据风，可换商业浅白财经风。原有 pair 或 series 仅用于明确要求的经典版或复现旧工程。
- `explain` 默认按[本稿独立创作](../../../engine/directed_motion.md)绘制。暖金、冰蓝和个人风格只确定视觉偏好。先找输入、作用过程和可观察结果，决定对象、空间和视角。旧版 conversion、dissect、sequence 或 spatial 仍支持复现。
- 类型按制作区确定，正文不触发。旧版单说风格按唯一归属补类型。个人风格和在编工程都要核对归属。续改不得隐式切换类型，收到新稿再按新请求判断。单说「原理解说」只选类型，不能挡住个人风格。

## 复现旧工程的制作单

下列参数仅由宿主准备。先取制作指令和原文，把表头、量纲、年份、出处及推导依据写入本次工程。演示数字明确写“假设”。年份之间为视觉插值。组内排名只能说明所选对象的顺序。禁止把名义总额写成真实增长率。缺年份、分母为零、单位不一致、数字与旁白冲突时先处理缺口，再出片。

使用 [入口](../scripts/run_mg.py)。从工作目录以参数数组调用，不将学员正文拼进 shell。只给 `--intent` 或从标准输入送入整句可预览路由。为有明确含义的原稿按下表填写临时制作单，内部以 UTF-8 JSON 交给 `--plan`。原稿和字幕去掉空白后应一致。只有两个同单位数值的短句可先用自动提取，再核对对象标签。其他情况由宿主读懂内容、填单和检查数字，不把分镜劳动交还学员。

| 内容关系 | 动效与输入 |
| --- | --- |
| 年度序列 series | labels 为 2 到 6 个对象，第一个是主角。rows 每行是连续年份和各列数值。单位 unit，来源 source。anchors 为若干 [字幕序号, 年份]，首尾覆盖全表，重复年份表示停住。整数为每句开始，序号的小数部分指该句所占比例。需要合并时才设 combine 为 true、group 为合计名、beats.join 为转场句的序号。可用 beats.ratio、question、launch、end 和 ratio 为首项与第二项的比较设置分格。按内容给 rankLabel、question、questionNote。跨国家地区才用 globe。标注跨越前一年的差额时指定 gapScale、gapUnit、gapDigits。 |
| 两项对比 pair | labels 和 values 各两项，unit 为一致单位。按原文标注 beats 中的 bars、second、grid、fill、answer。整数倍展示等分格，否则突出差值，零值不作除数。只有剪辑类内容才设 clip 并填写 windowLabel。 |
| 单位转换 conversion | quantity、price、rates 分别为 1 到 12 的数量、单价、两个正换算系数。base、unit、object、counter 为本币、目标单位、对象和量词。symbol 为对象图标。beats 中可标 goods、total、before、amount、shift、after、changed、wrap。 |
| 面积拼图 dissect | legs 给两条直角边正整数，宿主核算全等和直角。beats 可标 show、legs、corners、central、side、rearrange、unchanged、areas、first、second、sum、answer。只在合适的证明中使用。 |
| 三维演示 spatial | 先核对当前内容适用的动作。用 motion、phases 和 headings 编排每一幕，具体输入见下方。 |
| 因果过程 sequence | 每句对应一个 steps 成员，含 label、icon、input、output、action 及可选 actionLabel。图标选 file、chair、network、light、wave、gear、node 或 coin。动作选 pass、split、merge、filter 或 pulse。依机制决定对象去向，不能只换标题。 |

共有字段为 kind、title、lines 以及可选 source、spoken、speaker、tone、beats。每行宜 8 到 17 字。口播 spoken 允许按汉字读数字，保留原意和单位。每个 beats 时间点以 1 为首句。精细原理须与解说逐步绑定。超出已有图元时先向用户说明边界并预览新分镜，不生搬旧样片。

## 三维过程

- 先按正文提取要说明的机制。粒子生成水母用 particles，冰晶六重生长用 lattice。这两组动作只在题材和几何关系都适合时选用。其他原理按内容设计新的运动，禁止把旧标题或物体换词生搬过去。原理画风不锁定题材、动作或三维后端。
- 对 n 句旁白，phases 是 n+1 个从 0 到 19 严格递增的动作位置，可只取其中一段。particles 用 0–2 呈现目标，2–4 随机噪声，4–8 加噪与预测，8–13 引导生成，13–15 目标成形，15–19 同起点换条件。lattice 用 0–4 全景，4–6 分子，6–8 氢键，8–11 转动成环，11–13 晶格，13–17 凝华和分枝，17–19 多样性。把实际旁白的停顿对齐到相应位置。headings 每项依次给开始位置、结束位置、眉题、大标题，可追加一对对比标签。所有文字从新稿提取。
- 逐字稿按原文核对。用户只给创作提纲时，brief 保留原提纲，先核对扩写内容再用 approved_narration 记录确认的旁白。未经同意不得改写逐字稿。已有独立三维源文件时，读取原分镜、旁白和时间点，导入新工程再续改。输入目录名不参与路由。
- 三维渲染仅在支持 Metal 的 macOS 上用本机 clang++、系统图形库和 FFmpeg。先核对依赖和关键帧。缺项明确说明，未经确认不降级，不把未验证平台说成可用。内置着色和运算代码只从套件读取，不编译用户项目携带的代码。横屏重排为左画面、右讲解。动效速度只改变目标幕的动作曲线，字幕和声音时间保持原样。

## 声音与工程

- 依赖 Python 3.9+、FFmpeg/ffprobe、本地 HyperFrames CLI、Playwright 及其自带 Chromium 和可用中文字体。先查本机 PATH 和已有 npm 缓存中的 CLI。只使用本地预设音色或授权录音。可使用已有 Qwen3-TTS CustomVoice 的 MLX 环境，目录为用户数据区的 aixiao-cut/voice，含 .venv 和 model。其他平台用授权语音文件。不会自动安装或调用付费服务。
- 财经内容把年份和结论放在同一口气里。提问带好奇，转折留短停顿。科学演示先引导观察再说结果。先听至少两种读法，有误读、无谓停顿、播报腔、吞字就重读。讲解脚本按稿生成，音色选 Serena、Vivian、Uncle_fu、Aiden 或 Dylan，tone 描述场景和语气。禁止冒用用户音色。
- 入口的 `--out` 必须为新目录。提供 `--audio` 可用自己的录音，合成的长停顿才加 `--generated`。无录音时调用本地模型。自动分句使用语音能量估计，逐句回听后可用 `--starts` 指定校正后的起点秒数数组，首项为 0。先用 `--check` 看关键画面，再用 `--export 工程目录` 逐帧检查并导出。明确授权也可用 `--render` 连续运行。播放成片复查数字、图形、声音和字幕，程序不判断语义真伪和审美。
- 工程保留 project.json、picture、narration.wav、captions.srt、proof.jpg 和 verified.json，交付 film.mp4。新稿新工程。失败保留诊断，不能把 silent.mp4 当成片。
- 内置样式来自 [深黑](../templates/midnight.yaml)、[浅白](../templates/finance.yaml)、[暖金](../templates/explain.yaml)与[冰蓝](../templates/explain-blue.yaml)。续改用 `--previous` 加原话和新输出目录。每句字幕为一个可独立修改的幕次。需要精确色值、字体或音色时由宿主通过 `--props` 写入 palette 的 accent、bg、ink、gold，font、voice、speed、ratio 或 local 的幕次对象。只换音可给新录音或用 `--reread`。模板不存录音。
- 保存时给 `--previous` 和 `--save 名称`。换稿可直接点名，或用 `--preset 名称`，需要历史版本再加 `--version`。个人目录默认在用户数据区的 aixiao-cut/mg-styles，可通过 `--library` 改到独立目录。原作保留，恢复时读取原始样式和配音。仅当用户明确要保存才执行。

## 素材和授权

点阵地球的陆地采样来自 [Natural Earth 1:110m 陆地轮廓](https://www.naturalearthdata.com/downloads/110m-physical-vectors/110m-land/)。原理动画采用先拆讲解、按句对齐、再验证的工作流程。动画与渲染脚本独立实现，不依赖外部项目的代码或模型服务。
