---
name: video-case-auditor
description: 视频视觉审核与爆款风格蒸馏 Skill（服务 5-搜案例 自动审片与第 11/12 关《爆款风格蒸馏》《个人风格库》教学）。当用户要按关卡 4 层视觉硬门槛审核本地案例 MP4（快速输出 PASS/REJECT 与逐项原因），或把爆款参考视频蒸馏为 4 层视频视觉 DNA、Theme Token、3 种微升级方案并在人工确认后写入个人视觉风格库索引 style-library-index.json 时使用。不用于直接渲染第 01/02 关成片（交 text-motion-card / ppt-motion-course）、去公域爬取下载视频、改写课程教学大纲或调用付费云视频 API。
---

# Video Case Auditor（视频视觉审核与爆款风格蒸馏）

本 Skill 隶属 `aixiao-cut` 套件，融合 FFmpeg 抽帧与音轨信号分析、Remotion/HyperFrames 风格 `theme` Token 抽象，并严格同构本机文风工程闭环（4 层视觉 DNA + 负迁移防抄袭红线 + `style-library-index.json` 磁盘 SHA-256 防漂移 + 人工确认才入库）。

## 适用与反触发边界

- **负责**：
  - **模式 1（`audit` 审片模式，最高优先级）**：读取本地视频 MP4 与目标关卡 4 层视觉硬门槛规则（如 `rules/stage-01-text-motion.yaml`、`rules/stage-02-ppt-course.yaml`），自动抽帧并分析音轨，10 秒内输出 `PASS / REJECT` 及逐项证据原因，不合格直接打回；
  - **模式 2（`profile → library-index` 蒸馏入库模式）**：先按 `rules/non-transferable-blocklist.yaml` 拦截不可迁移对标（强剧情实拍 / 颜值跳舞 / 重电影特效），再拆解 VideoFactory 4 层视觉 DNA（见 `references/four-layer-dna-schema.md`），输出 `theme` Token 与 3 种微升级模式（模式 A 高保真骨架复刻 / 模式 B 跨行业换肤微升级 / 模式 C 只借节奏融入已有模板），经人工明确确认后按 `references/visual-style-library.md` 写入 `style-library-index.json`。
- **不负责**：
  - 不去抖音、视频号、小红书抓取或下载公域视频（归 `5-搜案例`）；
  - 不改写课程大纲或关卡文字正文（归 `2-文字`）；
  - 不替代第 01/02 关成片渲染（归 `text-motion-card` / `ppt-motion-course`），不自动向外部平台发布，不照搬原片台词、案例、水印或原品牌配色。
- **偏离与纠偏**：当用户要求“直接照搬原片台词与配色发抖音”或“顺手去抖音下 5 条视频并改第 11 关正文”时，立即指出越界与防抄袭红线，引导回到本地 MP4 审片或合规视觉蒸馏；若用户明确切换任务则保留已完成产物后交接。

## 输入与输出

- **输入**：本地参考视频 MP4 路径；审片模式另需关卡编号（`01` / `02`）或自定义规则 YAML；蒸馏模式另需微升级模式（`A` / `B` / `C`）、目标品牌配色与可选个人风格库目录。
- **输出**：
  - `audit` 模式：`<out>/frames/` 关键帧、`<out>/audit-result.json`（含 `PASS / REJECT` 与 4 层逐项判定）、`<out>/AUDIT_REPORT.md`；
  - `profile → library-index` 模式：`<out>/visual-profile.json`（4 层视觉 DNA，初始 `status: "draft"`）、`<out>/theme-tokens.json`、`<out>/DISTILL_CONFIRMATION.md` 一页确认单，以及经人工确认后更新并校验通过的 `<library_root>/style-library-index.json`。

## 标准工作流

### 模式 1：`audit` 自动审片（立刻给 `5-搜案例` 使用）

1. **检查输入**：确认本地视频 MP4 存在且已明确目标关卡（如 `01` 或 `02`）或自定义规则文件；缺失视频路径或未指定目标关卡时立即停止并追问，绝不靠猜放行。
2. **执行 10 秒抽帧与 4 层硬门槛审片**：
   ```bash
   python3 scripts/audit_video.py --video ./ref.mp4 --stage 01 --out ./audit-out --json
   ```
   如需叠加多模态人工抽帧核查标签（例如确认有真人出镜、官媒台标或水印），通过 `--observed-tags live_action,watermark` 注入，规则引擎会立即按严禁项硬打回。
3. **结论交付**：输出明确结论 `PASS` 或 `REJECT`、每层逐项判定原因与抽帧路径；凡判定 `REJECT`，直接打回并给出替换搜索方向。

### 模式 2：`profile → library-index` 爆款风格蒸馏与入库（第 11/12 关）

1. **不可迁移筛查与 4 层 DNA 蒸馏（仅生成 `draft` 提案，不自动入库）**：
   ```bash
   python3 scripts/distill_style.py --video ./ref.mp4 --upgrade-mode B --brand-palette "#0F2A24,#FAF6EE,#F5B82E" --out ./distill-out --json
   ```
   若命中 `rules/non-transferable-blocklist.yaml` 不可迁移对标（如强剧情实拍、颜值跳舞、电影级特效），立即拦截并给出可迁移替代方向，不强行蒸馏。
2. **人工确认停点（强制审批）**：向用户展示 `DISTILL_CONFIRMATION.md`（含 4 层 DNA、防抄袭负迁移红线、品牌配色替换对照与微升级模式说明）。未经用户明确回复确认，档案保持 `draft` 提案，**严禁直接激活为可调用模板**。
3. **确认后写入风格库并校验磁盘防漂移**：
   ```bash
   python3 scripts/style_library_index.py register --library-root ./my-style-library --profile ./distill-out/visual-profile.json --theme ./distill-out/theme-tokens.json --confirm --json
   python3 scripts/style_library_index.py verify --library-root ./my-style-library --json
   ```

## 失败与部分成功处理

- **视频不存在、损坏或缺少 ffmpeg/ffprobe/Pillow**：立即停止并回报具体缺失工具或路径错误，不输出伪造的 `PASS` 或空 DNA。
- **确定性音轨信号处于混合模糊带（如音乐+轻人声）**：如实标注需结合抽帧/听审复核的原因；在 `--strict` 模式下不放行 `PASS`，绝不把低置信推断伪装成确定性通过。
- **防雷同校验失败（品牌主色与原片主底色过度雷同或缺少负迁移红线）**：`style_library_index.py` 拒绝以 `confirmed` 状态入库，保留 `draft` 草案文件供修改后重试，绝不部分篡改现有索引。
- **磁盘索引路径越界或 SHA-256 漂移**：`verify` 立即阻断并报告具体漂移条目，不自动覆写原文件。

## 确定性脚本、规则与测试资产

- 硬门槛规则：`rules/stage-01-text-motion.yaml`、`rules/stage-02-ppt-course.yaml`、`rules/non-transferable-blocklist.yaml`
- 工程规范参考：`references/four-layer-dna-schema.md`、`references/visual-style-library.md`
- 确定性脚本：`scripts/audit_video.py`、`scripts/distill_style.py`、`scripts/style_library_index.py`
- 契约与测试：`skill.contract.yaml`、`tests/self-test.json`、`tests/test_video_case_auditor.py`
