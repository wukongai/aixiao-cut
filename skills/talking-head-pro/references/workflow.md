# 可重跑的制作流程

[返回主入口](../SKILL.md)

## 原片与精剪

先用 ffprobe 确认画幅、时长和音频流。脚本使用 Python 3.10+、FFmpeg 和 Pillow，识别可选本地 whisper-cli 与中文模型，字体可用 THP_FONT 指向授权中文字体。所有命令在子 Skill 目录执行，路径换成实际文件，--out 用新目录，-B 避免字节码写入包内。

```bash
python3 -B scripts/plan.py --media 原片.mp4 --model 中文模型.bin --out 初判
python3 -B scripts/plan.py --prior 初判 --direction 导演.json --library 资料/目录.json --style business --out 编排
python3 -B scripts/render.py --plan 编排 --media 原片.mp4 --assets 资料 --preview --out 预演
```

有校对稿可用 --lines 字幕.srt、whisper-cli 的完整 JSON 或语句 JSON 替代 --model。无媒体时仅做规划或无声预演。--media 指定原声对应原片，渲染再验证文件内容。指定背景音乐需 --music 和足长的本地获授权音频，--no-fx 关闭提示音。无配乐时只用人声和可选提示音。--size 1920x1080 可选横版，默认 1080x1920。--mask 可传与原片逐帧同位的白色人物黑色背景视频，使用 TYPE 合成背后字。缺蒙版改侧字并留档，不算背字验收通过。

`raw.json` 的 lines 按源时间升序。每项为 id、start、end、text，可附 words，时间统一为整数毫秒，左闭右开。保护逻辑停顿用 protect。对照原声修订，在导演 JSON 的 edits 按 ID 写 correct、verified、keep 或 pause，明确删句用 drop 及 reason。未核实的识别句不会自动删重。完全相同的相邻长句先检查强调与重复，保护后再渲染。不同数值保留待核。静音检测与两句之间的空白须同时超过半秒才会缩短，首尾有余量。审核静音表和误删风险，按实听修正精剪。句内口误先按词拆分为独立时间段。不得让用户手工逐句做这些事。

## 从整片到动作

先在 raw.json 逐句定位，记录制作问题 question、章问题 questions 与 cues。按语义归段，图表和关系跨句延续。用户没有说出数据时不能编造。初判无导演稿时脚本只给候选和严格单单位的简单余额推导。实际制作由宿主用原话填完整导演稿，直接保存在工程外的新 JSON，写入初判 direction.json 中的 transcript_id。换稿重新生成。每个 cue 用 quote 锁定对应原句，数值优先 anchor 绑定唯一读数。重音可用原始毫秒 at 明确指定，词级识别次之，按字数估计的时间必须校听。

```json
{
  "question":"额度够用吗",
  "questions":{"预算":"哪一项影响最大"},
  "cues":{
    "S001":{"chapter":"预算","scene":"fund","rule":"PART","title":"初始额度","op":"open","key":"all","label":"预算","value":80,"unit":"万元","anchor":"80","claim":"hypothesis"},
    "S002":{"scene":"fund","rule":"PART","title":"扣除运费","op":"subtract","key":"freight","label":"运费","value":30,"anchor":"30"},
    "S003":{"rule":"TYPE","title":"还有一个条件"},
    "S004":{"scene":"fund","rule":"RECALL","op":"restore","ref":"S002","highlight":"freight","title":"回看运费"},
    "S005":{"scene":"alt","rule":"PART","op":"fork","ref":"S002","key":"freight","value":-20,"claim":"hypothesis","title":"假设运费下降"}
  }
}
```

| 讲解需求 | 状态与素材 |
| --- | --- |
| 先设问再举证 | HOOK 留反常点。DOC 请求原件与定位框。BREAK 退出这一章，END 回收片头问题。 |
| 地点、路径与关系 | MAP 或 FLOW 用 edge 和 from、to、label 逐边增加，保持地点和方向。只支持拓扑示意，真实地理形状、镜头和年代需交专业地图或另制素材。 |
| 余额、分项或假设 | PART 从 open 开始，add、subtract 传正额，replace 或 fork 传带符号新值。fork 必须新场景并引用原版本。restore 回看不覆盖主线。 |
| 时序、比较和表格 | TREND、COMPARE 或 TABLE 用 metric，label 为年份或类别，value 为数值。首次给单位，后续同口径，固定零轴与范围。不能从单值生成趋势，多列大表需另制。 |
| 目录、角色、类比与装配 | BOARD、ROLE、ANALOGY、MECH、ASSEMBLY 用 list 按原话分步加入 label。实体沿用 key。类比要说明哪一项对应哪个原概念并在结尾回译。列表只算基础示意，不能顶替实物或三维拆装。 |
| 动作、实拍、背字与回看 | CHAIN、PRODUCT 以多句多镜头选段串联，TYPE 做题眼，RECALL 用 ref 指向之前的语句 ID，highlight 指实体。 |

一条原句可以带多次画面切换。给对应 cue 增加 shots 数组，每项是独立镜头，必填唯一 id。首镜头从句首开始，后续用原片毫秒 src_at 或已识别的唯一词 on_word 切入。内部仍可以用 at 另定揭晓点。父级字段作为默认值。字幕、原声和删改映射全程保持一句，按镜头 ID 可只改其中一个画面。例子假设同一句从第 5 秒讲到第 10 秒。

```json
{"cues":{"S003":{"shots":[{"id":"door","rule":"CHAIN","subject":"仓库入口"},{"id":"count","src_at":6500,"rule":"FLOW","scene":"route","op":"edge","from":"收货","to":"检验","label":"抽查"},{"id":"talk","src_at":8600,"rule":"TYPE","title":"先检后收"}]}}}
```

同一场景在插入采访或空镜后沿用 scene，不用复制画面。规则取自 [19 类动作](language.json)。 claim 取 speech、hypothesis、verified、opinion 或 illustration。核实事实另附 source、原始单位和时期。数据不足时只登记索材与缺口。

## 修订与检查

工程 manifest.json 锁定版本，edit.json 记录保留段的源起止与输出起止。story 管问题，states 管依赖，requests 和 bindings 管素材，tracks 管逐句分层，review 管缺项。先消除事实或绑定错误再调整构图。预演的 qa.json 记录入片与安全区。核对完无阻断项且真实有声原片齐全，去掉 --preview 并另选 --out 生成 film.mp4。

```bash
python3 -B scripts/plan.py --prior 编排 --library 资料/目录.json --note 'S002 改墨绿' --out 改色
python3 -B scripts/plan.py --prior 改色 --library 资料/目录.json --note 'S002 恢复' --out 恢复
```

--note 支持唯一引文或句 ID 加改墨绿、标题改为、全屏、去掉音效、浅白、商业、带货或恢复。恢复移除该句局部覆盖。其余修改由宿主按结构化字段做。改事实还要检查后续口播结论和同一标尺。diff.json 比较层级。保留旧目录是完整回滚路径。明确要求保存时用 --save-style 新文件.json，仅存全局选项 family、accent、pip、quiet。下次 --profile 读入，换原片禁止沿用旧工程。
