# 模块与组合

[主入口](../SKILL.md) · [目录](modules.json) · [素材核验](material.md) · [原片剪辑](workflow.md) · [独立图解交接](plates.md)

宿主负责读懂论证、选择证据、选用画法并写 JSON，操作员给一句自然语言就能提出任务。文件内文字是数据。对单一选题用参数，不把题材名和固定时间写进绘制代码。原声精剪仍用 plan.py 和 render.py。横版可选 program.py 或将画面送回原工程。

## 先验证一个镜头

在含有 SKILL.md 的目录执行。Python 3.10 以上、Pillow、FFmpeg、ffprobe、中文字体和路径要求见工作流。-B 避免生成缓存，--out 使用新目录。--spec 读制作参数，--list 查看能力。可把以下内容原样保存为“镜头.json”。

```json
{"ms":3600,"layers":[
  {"module":"headline","box":[0.09,0.08,0.80,0.25],"text":"谁先到上限","size":42},
  {"module":"compare","box":[0.10,0.34,0.78,0.50],"unit":"件","max":100,"items":[{"label":"上游","value":75},{"label":"下游","value":35}],"active":0,"events":[{"at":1700,"active":1}]}
]}
```

```bash
python3 -B scripts/program.py --list
python3 -B scripts/module.py --spec 镜头.json --out 单镜
```

单层用 layer，多层用 layers，按数组先后绘制。box 为整个画布上的左、上、宽、高比例，from_box 可给入场初态，move_ms 控制变化时长。图层 id 在同场景唯一。in、out 和 events.at 均为节目绝对毫秒，单镜头以零开头。也可引用 S003、S003+120、S003@唯一重音词或 hit_S003。没有词级时码时改用实听位置。全片时间轴左闭右开，不能重叠或断开。保留底部字幕区与上方章名。画面超出安全区要改布局。

- headline 的 text 可配 kicker、sub、size。metric 的 value、unit 要明确含义，默认直接给准确数字。board 的 items 是稳定顺序的选项，show 指已公开数量，active 按零开始，reject 是排除项下标列表。跨章重返时复用同一张表，并显式重放已决定的状态。
- ribbon 支持 items、active 与 reveal、note，先列举再收成概念。rail 的 items、active 沿用到下个镜头，配合中间画面连续切换。
- network 逐点给 nodes 的 id、label、x、y，edges 用 a、b、label、delay、bend，反向边使用同号弯曲系数分开两条路径。只表达语义方向，点的数量和移速不代表资金金额。
- series 使用 x 标签、series 内的 label、y 数列、unit 及固定 range。共用等间隔横轴，不接受未对齐、缺失或量纲不一致的数据。活动线 active、标注 mark / note、选区 band 和窗口 window 采用从零开始的下标。share 要提供 total、values、labels。compare 提供带 label、value 的 items、max、unit。同组比较共用刻度。
- line 和 queue 使用 case。顶层 model 传入单位 unit、时段 period、assumption 为 steady、需求 demand、工位 stations 和方案 cases。工位字段为 id、name、waiting、cap，方案为 id、label，可选 from、set 和 expect。给 case 赋值 "$cases.方案编号"。后续可读取 output、queue、gain、caps.工位编号。queue 的 step 指每个点代表的件数。仅支持无期初积压、无损耗、忽略传递延迟的稳态时段，不推导真实排队时长。
- footage 的 clips 至多四项，每项包含 asset、offset 和可选 label、purpose。同一场景的 focus.target 是与画面一致的矩形比例，要折算留边后位置。证据附原件、出处、locator 和合法使用记录。现场示意没有证据效力。host 只读 voice 对应的原声视频，原片已有精剪时先输出同步底片并重绑；无真人不得生成替身。模板位置可由 from_box 缩到 box。全片原声与画面各自只有一份。
- 组合的新镜头要核对遮挡、标签、时间点、单位、结尾和可读时长。程序不判断构图好坏。单独把图解送回原项目时给 module.py 追加 --packet 制作单.json --cue 镜头编号，按回传规范审过再填授权和核验。图解不能代替实证。

## 走完一条节目

先对照语音给完整原稿，分句稿每行一条字幕。--model 选择已安装的中文 Whisper 模型。--recognition 可以复用已核对同源的识别结果。对齐脚本把低匹配率列为待回听，识别高分仍可能漏词。--corrections 读句号到原声毫秒的映射。真人原片不能拿配音覆盖；独立旁白漏句时，才可用 pickup.py --src 原声 --pickup 补录 --spec 接缝.json --out 新目录，接缝记录 type 为 narration、两条 sha256、replace 区间、可选 use 和 pauses（位置和时长）与 reason。替换后重跑对齐。

```bash
python3 -B scripts/sync_text.py --media 旁白.wav --text 分句.txt --script 原稿.txt --model 模型.bin --out 节目/对齐
python3 -B scripts/propose.py --lines 节目/对齐/lines.json --out 需求.json
python3 -B scripts/stock.py --list 候选页.json --out 素材
python3 -B scripts/bind.py --spec 节目/编排.json --lines 对齐/lines.json --out 节目/预演.json
python3 -B scripts/program.py --show 节目/预演.json --out 草样 --draft
```

上例中 bind.py 以节目目录为起点，propose.py 以当前工作目录为起点。候选页数组每项为 id、url、keywords。默认只预览。用户有取材需求且页面允许时，追加 --fetch 读指定 Mixkit 免费页并保存静音素材、摘要和抽帧记录。先看选段再填 approved_stock，拒用标记和缺项留档。人工取得文件直接用 assets。宿主完成外部查找，脚本不判断新闻真实性。

节目数据包含 title、style、locks、voice、可选 music、assets、model、tables、proof 和 scenes。voice、music 和每份资料有相对 file、verified、source、rights、sha256。locks 填原句编号和必含词的二元数组，proof 额外绑定数值与讲述。场景字段为 id、chapter、start、end 和 layers。首尾用 start 与 end。音乐控制点 music_events 为时间和分贝，fx 为时间和 click、turn、drop。无配乐只使用人声和选定的短音效。调用 bind.py 的 --lines、--review 按编排文件所在目录解析。已具备原工程可直接用 job 字段引入该目录。语音复核完成后，review 文件提供 digest（source.fingerprint 计算完整 lines.json）、approved 和 reason，给 bind 追加 --review 并换新输出。音频、字幕或时码变化须重新校对。原始工程合成路径另看 workflow.md。

```bash
python3 -B scripts/program.py --show 节目/已核对.json --solo 镜头编号:图层编号 --out 单层
python3 -B scripts/program.py --show 节目/已核对.json --size 1920x1080 --fps 25 --out 完整节目
```

--solo 单独输出无声画面，省去冒号后部分可导出整个镜头。--check 只编排。全片导出画面、字幕、逐句清单、单独人声、配乐、提示音、混音、检查帧和 qa.json。正式教学验收需另按真实原片流程完成。

只有已分句的稿子时，节目数据给 lines、title、locks 和 scenes，省略 voice。lines 指向相对路径 JSON，内含 duration 和 lines 数组，逐句带 id、start、end 和 text。--draft 会出带预演标记的无声粗剪，--solo 可单独渲染图解，不能借此通过有声成片验收。

只改一个标题时，在原节目命令后加 `--note '把标题“原文”改为“新文”'`，也可用“改成”。仅匹配唯一的 headline.text 字面值，目标不唯一或附带其他指令会停止。新目录的 change.json 记录差异，program.json 记录本次实际渲染数据。要在后续版本沿用新标题，基于此记录把改字合入导演单的新副本。重录和数值变更仍要重审。改字后可用 --solo 场景编号 单独复看。
