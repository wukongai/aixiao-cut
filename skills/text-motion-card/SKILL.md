---
name: text-motion-card
description: 第 01 关专属纯文字动效视频剪辑 Skill（仅纯 BGM，严禁人声与水印）。当用户要按固定风格把 40–120 字短文案（如书单金句、痛点观点、职场 3 条清单）做成 9:16 竖屏纯文字动效 MP4，或在暖白书单治愈风、暗黑冲击痛点风、极简快讯清单风之间一键切换风格时使用。不用于需要人声配音、PPT 课件图文、实拍/空镜混剪、修改课程大纲或搜集公域案例的场景。
---

# Text Motion Card（第 01 关｜纯文字动效 + 纯 BGM）

本 Skill 隶属 `aixiao-cut` 套件，把“底色 + 大小字排版 + 动效节奏 + BGM 情绪”四件套打包为 3 套强反差 YAML 模板，并用确定性脚本执行中文字体探测、9:16 手机安全区硬校验与 MP4 渲染，彻底告别抽盲盒。

## 适用与反触发边界

- **负责**：
  - 接收 40–120 字中文短文案，拆解为清晰的分页大纲（含高亮关键词与误区划掉词）；
  - 在 3 套预置高反差模板间 1 句话秒切（支持风格 A 左对齐对照变体）：
    - 风格 A｜暖白书单治愈风：`templates/style-a-warm-book.yaml`
    - 风格 B｜暗黑冲击痛点风：`templates/style-b-dark-impact.yaml`
    - 风格 C｜极简快讯清单风：`templates/style-c-minimal-list.yaml`
  - 严格执行纯 BGM（自动生成对应情绪免版权纯音乐，或使用用户传入的本地 `.mp3/.wav`）、零人声、零测试水印、9:16 竖屏与手机安全区自动校验（上留空 ≥15%、下留空 ≥22%、右留空 ≥15%）。
- **不负责**：
  - 不生成或叠加人声配音与口播字幕（需要配音与课件图文时转交 `ppt-motion-course`）；
  - 不添加真人出镜、实景视频或复杂插画；
  - 不修改训练营教材大纲，不搜集公域案例，不调用付费云 API 或自动外发平台。
- **偏离与纠偏**：若用户提出“给我加人声配音、做 PPT 课件图或搜抖音参考案例”，先简短说明本 Skill 专注纯文字 + 纯 BGM 动效，提示可切换至第 02 关 `ppt-motion-course` 或对应工作流，并询问是否继续当前纯文字片。

## 标准工作流（先审大纲，再渲染）

1. **检查输入**：确认用户已提供短文案与期望风格（默认风格 A）；文案为空时立即停止并请用户粘贴 40–120 字短文案，绝不编造发布稿。
2. **生成分页大纲与预览工程（默认 dry-run，不写 MP4）**：
   ```bash
   python3 scripts/run_text_motion.py --style A --text "<用户短文案>" --out ./demo-b
   ```
   向用户展示生成的 `OUTLINE.md` 分页大纲、选定风格参数与安全区预检结果。
3. **确认停点**：必须等待用户回复「确认，开始渲染」或明确同意后，才带 `--render` 执行真实 MP4 渲染与落盘。
4. **执行渲染与 3 眼自动验收**：
   ```bash
   python3 scripts/run_text_motion.py --style A --text "<用户短文案>" --out ./demo-b --render
   ```
   一键秒切风格时，只需把 `--style` 改为 `B` 或 `C`（或加 `--align left` 做暖白左对齐对照）；替换自定义音乐加 `--bgm <音乐文件>`。
5. **汇报 3 眼验收结果**：读取 `qa/qa-manifest.json`，向用户明确汇报固定风格一致性、中文字体状态、手机安全区校验结果与最终 MP4 路径。

## 失败与部分成功处理

- **安全区或水印校验失败**：脚本立即阻断渲染并列出越界元素坐标或禁用词，提示精简超长句子或收紧边距后重试，绝不静默导出翻车成片。
- **缺少中文字体或缺少 ffmpeg/Pillow**：如实报告缺失组件与对应安装命令；已生成的 `OUTLINE.md` 与 HyperFrames `index.html` 工程保留供审阅，不把部分产物宣称为成片完成。
- **自定义 BGM 文件不存在**：停止渲染并提示检查音频路径，或移除 `--bgm` 回退到内置免版权情绪 BGM。

## 输入与输出

- **输入**：40–120 字中文短文案、风格代码（A/B/C）、可选对齐覆盖（`center`/`left`）与可选本地纯音乐文件。
- **输出**：`OUTLINE.md` 分页大纲、`index.html` 9:16 HyperFrames 工程、`qa/qa-manifest.json` 3 眼验收报告，以及确认后渲染的纯 BGM 无水印 MP4 成片。

## 确定性脚本与测试资产

- 风格模板：`templates/style-a-warm-book.yaml`、`templates/style-b-dark-impact.yaml`、`templates/style-c-minimal-list.yaml`
- 主执行脚本：`scripts/run_text_motion.py`
- 契约与自测：`skill.contract.yaml`、`tests/self-test.json`、`tests/self_test_check.py`、`tests/test_text_motion_card.py`
