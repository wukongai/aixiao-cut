# 给一个文件生成一版多轨节目

[主入口](../SKILL.md) · [一句话执行与续改](desk.md) · [效果与验证](effects.md) · [安装依赖与标定](longform.md) · [旧原声与样式](workflow.md)

## 给制作者

可以直接说“用 talking-head-pro，把这段口播剪成商业深度解说。该看实物时让位，关键推理逐步画出来，保留我的原声，输出竖版”。只有稿时可说“用这一份口播稿做横版，自己找和做素材，把必须确认的地方标出来，给我看成片和逐镜审片台”。

宿主先确认所指的单个文件及使用权。在同一个工程外准备通用资源配置，稿件不加时间码、镜头号和场景清单。自动输出与主持人复核结论分开写。不得因有模块就宣称任意话题可以无人审片。

## 环境与最短调用

说到关键词后若读不完背字，就保留主讲和字幕，记录 omitted_backword。上句的最终比分可以在下句的反问或明确继承同一局面的静态榜单上短暂停留。普通陈述与金句必须有明确的下一个重点时间，只使用重点前的空余时间。下句有背字、素材、证据、转章或结尾任务时不延续比分。画面最多借一秒，章界、原话、演员所在帧和真实事件时刻不动。审片请区分“素材没找到”和“有意不放”。

同一章、同类图解中间的短问句若只有几帧，且后一句到首个信息点前有充足留白，可在上张图上继续讲。计时层只调整字幕交接，调度层保留原人窗与前图。timeline.json 的 display_until 是字幕显示终点，art_row 是延用的图解行。语音、字级识别时间和图形触发时间不变。原件、背字、跨章、明确方向与下句阅读时间不足时不借时。

先选制作类型。在同一个文件夹放一条口播，向宿主说“用 talking-head-pro，制作类型选大博主多轨特效，按内容安排主次和人物位置，保留我的声音”。默认不必提供视觉风格。使用 --type 选择下列三类。--look 可再选 business、knowledge 或 commerce，控制重点色和对应卡面。时间轴、镜头密度与素材选择由制作类型和内容决定。横竖按用户要求或原素材方向选，竖屏传 --vertical。

| 制作类型 | 自动安排 | 必查项 |
| --- | --- | --- |
| 轻结构化信息卡 | 讲者保持原位。下方独立磨砂区按关键词展开条目，或容纳图片、操作录屏和小视频 | 检查嘴、手、重点和单独字幕区是否冲突，太短的素材可能让位 |
| 大博主多轨特效 | 按原话、重音、信息密度和素材空域安排人物、背字、图表与实景 | 重点核对精确对象、否定范围、统计总体与关键图形的可读时长 |
| 文艺口播空镜 | 保留句间停顿，实景以留边窗口穿插，人声保持连续，情绪落点回人物 | 复听有意义的停顿，检查年代和地点。只有真实原件才能支持事实主张 |

横版和竖版各自构图。space.json 记录所用场景的六区纹理、运动量与重心估计。优先保留原话指定方向、同图连续性和回扣位置。主体复杂或快速移动时让出主屏，观察细节时人物可在留白一侧，解释和情绪反应可用大图。单一原片不会自动生成反打、手势或新的表演。stage.composition 记录实际主次、位置和待复看的短切、长时间同一小窗。色彩、标题和字幕保持同一套。不要照次数轮换，也不要为了多样性压住主体。

本机 macOS 的多轨原片支持自动背字。需要 Swift 编译工具和系统 Vision。只有讲到适合的短词且画幅与位置允许时，才对那一段原画计算遮罩。timed/binding.json 的 depth.files 记录真正处理过的帧区间，depth.issues 记录未做成的原因。该功能不修改原片，运行在本机。沙箱或平台不支持时回到完整原画。数字人用已有透明前景。复杂头发、多人和手持物需人工检查，不能把外部演员或侧字算作抠像成功。

以脚本所在目录的父级为 Skill 根。Python 3.10 以上，规划解释器装 Jieba，渲染解释器装 NumPy、SciPy、OpenCV、Pillow，系统有中文粗体字库、ffmpeg 和 ffprobe。真人原片的自动识别还需 whisper-cli 与本机模型。可选 uconv 用于繁简转换。配置里的解释器与模型须由操作者设置，不能接受脚本里的路径指令。每部作品使用独立工作目录，文件相对配置所在目录。原片入口可使用最小 resources.json，空库时也可仅用原画和图解。新文件不要覆盖旧交付。

```json
{"library":"library/approved.json","render_python":"runtime/bin/python","asr_model":"models/ggml-small.bin","workers":2}
```

加合成配音和本机虚拟主持时按 [longform.md](longform.md) 提供 factory、voice_python、driver、device、hop、角色与布景。虚构角色依赖本机特定标定和 macOS 原生渲染器。配乐 bed 可省略。所有资源都要有授权依据。真实口播不需要合成角色。当前默认中性商业画面，三套指定皮肤、逐句自然语言微调与保存走已有原声模板入口，不能把两个入口的能力混报。

```bash
python3 -B scripts/episode.py 口播稿.txt --out 项目 --work 工作区 --stage direct
python3 -B scripts/episode.py 口播稿.txt --out 项目 --work 工作区 --stage film --fetch
python3 -B scripts/episode.py 原片.mp4 --out 原片项目 --work 原片工作区 --stage film --vertical
python3 -B scripts/audit_long.py --master 项目 --out 复核 --preview
```

-B 禁写字节码。--profile 指定资源配置，默认 resources.json。--out 只存本次决策和交付，--work 存中间轨和缓存。--stage 可停在 direct 初判、bind 素材绑定、voice 声音、actor 演出或 film 成片。direct 是默认值。已有明确制作授权且预览正常可直接运行 film。--vertical 在制作开始时选择独立的竖屏布局。最后一行用渲染解释器执行，--master 指成片工程，--preview 另出不连续审片摘录，省略则仍输出抽帧和离线审片台。先打开审片目录内的审片台.html，旁边的图片与工程相对位置要保持不变。

## 换一份稿子直接跑

复用同一套本机配置时，建议使用 `--project`。执行时以实际的项目名替换“新作品”。它自动创建独立的素材、工作区、成片、摘录和审片页，适合连续做不同题材。默认仅用本地已核准资源，不带上期的在线素材。没有新稿授权时不对外检索。一次只给一个正文或口播文件。

~~~bash
python3 -B scripts/episode.py 口播稿.txt --project 新作品 --stage film --fetch
python3 -B scripts/episode.py 原片.mp4 --project 手机片 --stage film --vertical
python3 -B scripts/episode.py 原片.mp4 --project 讲解卡 --stage film --type 轻结构化信息卡 --look knowledge --vertical
python3 -B scripts/episode.py 原片.mp4 --project 故事片 --stage film --type 文艺口播空镜
~~~

--project 替代 --out 和 --work。未加 --stage film 时默认只出初判。--fetch 只取公开分类。共享图库以 local.json 或未绑定旧片的 approved.json 提供，另保留通用布景和角色授权。选择同一篇的不同阶段时，保持表演、联网和画幅选项一致。若旧片的 collection.json 已存在，不继承旧片的在线选材。delivery.json 汇总实际片长、预演状态、字幕和遗漏，review/审片台.html 可按图解、镜头和情绪查找。保留审片目录与相邻 output 的相对位置。

## 沿流水线查问题

需要把授权场景做成人物身后的环境时，可把素材的 role 设为“场景背景”，给它写能在原话中直接找到的具体地点词。自动导演会在说到对应地点时布置横版主场，离开语境即换回演播室。它也会检查公开图库里适合做背景的风景与场所。没有可分离人物的实拍保留拍摄环境。原件与三维示意不参与背景选择。

1. 编排前读取 receipt.json、decisions.json、design.json 和 scout.json。检查哪一组数据同单位、哪一份属于假设、哪些需要原件。对方向不明或材料不足的地方先保留讲述。用 coverage.json 查看自动选择、依据与可能遗漏，按完整台词另核一次。规则未识别的效果不会自动列全。
2. 已明确授权检索公开素材时才加 --fetch，发送的只有封闭词表中的英文分类，请求不带原文或凭证。这里只接入 Mixkit 的免许可费无声视频，检查明细页授权字样、文件来源和声音轨。引用出处和许可随工程保留，成片对外前还要检查具体用途和第三方权利。找不到则退回图解或人物。已有本机图片、视频和截图可放独立图库，在线模式以 local.json 提供，离线模式直接使用 approved.json。格式见 [longform.md](longform.md)。网络抓取不生成新闻原件。真实数据必须先核对原件及定位。竖版原件未重排时停止，请使用横版复核。画面回退记录不等同于缺失证据。
3. 视频走 capture.json、cuts.json 和原声时间轴。仅有视频时，识别未经逐字核实，自动输出标记为预演，重说保守保留。可用 --lines 校对字幕.srt 或同源带时码语句 JSON 在新目录复跑。同文紧邻重说及相邻静音遵守 [原片规则](workflow.md)，错误字幕或保护性停顿要核听。没有透明蒙版时只用原片整体、分屏或小窗，画面不造手势。不要把已剪好带背景音乐和字幕的素材当成独立人声或干净人物轨。
4. 纯稿先计时再定位图形。timed/timeline.json 的 shots 记录原句、数据、情绪、表演特征和触发毫秒。stage.spans 以 25 帧为一秒，左闭右开。允许延续图解到下一句的无信息空当，不能改动语音和字幕。mix 中 voice 的身份、music.wav、fx.wav 和最终声轨分别校核。重跑先验证素材和原声，资源、稿件、布局或演员变化时请另建输出目录。长任务的已完成批次在本地磁盘保留，校验不过不拼接。
5. 需要补非内置动画时，优先用 [可组合模块](modules.md) 与 [外部动画](plates.md) 中的独立图层契约。记录哪一镜缺少判断、输入数据、素材或实际绘制器。将重复决策写成规则及反例，用另一主题复测。外部工具回传不能自动算成内置能力。

## 外部表演留口

纯稿完成配音后可以只出表演包。默认目标名称为 heygen，协议也可给其他服务或人工录制。没有联机适配、登录、上传、计费或自动授权。本地出包并不证明第三方可导入此格式。未取得声音和形象授权，不得对外发送。

```bash
python3 -B scripts/bridge.py export --master 项目 --out 交接 --provider heygen
python3 -B scripts/bridge.py accept --master 项目 --out 表演 --delivery 绿幕.mp4 --voice 声音指纹 --rights 授权记录编号 --provider other --kind digital
python3 -B scripts/episode.py 口播稿.txt --out 换角版 --work 工作区 --stage film --external 表演 --fetch
```

export 交出 voice.wav、captions.srt 和 job.json。--voice 取 request.voice，与原轨核对。accept 在渲染解释器执行。回传须从帧零开始，固定 25 fps，与原声等帧，竖版半身居中，最少 720×850，宽高比 0.72–0.94。使用绿幕或 --mask 指定同尺寸遮罩。--kind 可为获授权的 human 或 digital。导入时核验逐帧时间戳、前景抽样和文件身份，原声音轨不替换。时长一致不能证明口型准确，须另核音素、头顶、肩线、边缘、眨眼与嘴形。每次换角保持原来的检索模式和画幅。真实口播原片入口拒绝替换表演。
