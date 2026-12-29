---
name: ppt-motion-course
description: 第 02 关专属 PPT 与图文动效短视频剪辑 Skill（配音 + 补图 + 同步字幕）。当用户要把 80–200 字干货文案、课程要点、现成 PPT 截图或新闻配图做成 9:16 竖屏动效微课/白板手绘科普/热点新闻图文快讯视频，并要求优先读取 assets 文件夹图片、缺图自动渲染卡片补齐、按真实配音时长对齐切页与守住手机安全区时使用。不用于 0 配图纯文字纯 BGM 短句（交 text-motion-card）、真人口播拍摄剪辑、修改教学大纲或搜集公域案例。
---

# PPT Motion Course（第 02 关｜PPT 与图文动效 + 配音补图）

本 Skill 隶属 `aixiao-cut` 套件，把“课件版式模板、双通道素材补齐、真实配音时长对齐与手机安全区校验”全部封装成确定性脚本与 3 套强反差 YAML 模板，换任何干货都能一键复刻同款课件质感。

## 适用与反触发边界

- **负责**：
  - 优先扫描工作目录及 `assets/` 中的现成 PPT 截图、新闻图片与录音文件；
  - 缺图页面自动用统一风格渲染结构化课件卡片 / 白板手绘 SVG / 新闻图文卡补齐，并同步生成 `MISSING_IMAGE_PROMPTS.md`（中文生图与图库搜索提示词）；
  - 在 3 套预置强反差风格间 1 句话秒切：
    - 风格 A｜浅米白学院微课风：`templates/style-a-academy-course.yaml`（自然中文配音 + 底部安全区同步字幕 + 轻微推近）
    - 风格 B｜白板手绘科普风：`templates/style-b-whiteboard-sketch.yaml`（纯白手绘纸底 + SVG 描边与红笔圈重点 + 配音与同步字幕）
    - 风格 C｜热点新闻图文快讯风：`templates/style-c-news-flash.yaml`（主题大图 `contain` 不裁切 + 醒目大字条 + 节奏鼓点纯 BGM 快切）
  - 按每句配音的实际 `ffprobe` 时长重算切页时间轴与 `subtitles.srt`，保证声画同步、主图不裁切、无水印且字幕严守底部 22% 以上手机安全区。
- **不负责**：
  - 不做纯文字无图纯 BGM 短句（请切换第 01 关 `text-motion-card`）；
  - 不强行捆绑安装第三方外部手绘仓库（白板风格已内置自包含 SVG 描边动效；若需外部开源手绘扩展仅给可选说明）；
  - 不调用未授权付费云生图/云配音 API，不修改训练营正文大纲，不搜集公域案例或自动外发平台。
- **偏离与纠偏**：当用户要“纯文字不要配音和卡片”时引导切换至 `text-motion-card`；当用户要求“自动抓抖音热点视频或直接发公众号/布丁”时说明越界边界并询问是否回到本关课件视频制作。

## 标准工作流（先看分镜与素材清单，再渲染）

1. **检查输入**：确认用户提供了 80–200 字干货文案（必填）及可选的 `assets/` 图片或自有录音目录；文案缺失时立即停止并请用户粘贴干货要点，不编造课程内容。
2. **生成分镜大纲、素材映射与缺图清单（默认 dry-run，不写 MP4）**：
   ```bash
   python3 scripts/run_ppt_course.py --style A --text "<干货文案>" --assets-dir ./assets --out ./demo-b
   ```
   向用户展示 `OUTLINE.md`（每页主画面文案、高亮重点、已命中用户图片或自动补卡标注）及 `MISSING_IMAGE_PROMPTS.md`。
3. **确认停点**：必须等待用户回复「确认，开始渲染」或明确同意后，才加 `--render` 执行配音合成/对齐与 MP4 渲染。
4. **执行声画对齐渲染与 3 眼校验**：
   ```bash
   python3 scripts/run_ppt_course.py --style A --text "<干货文案>" --assets-dir ./assets --out ./demo-b --render
   ```
   - 切换风格 B 白板手绘科普：`--style B`
   - 切换风格 C 热点新闻图文快讯：`--style C`
   - 指定第 2 页用指定截图或使用自有录音：`--slide-image 2=./my-ppt.png`、`--voice ./my-voice.mp3`
5. **汇报 3 眼验收结果**：读取 `qa/qa-manifest.json`，汇报声画时长对齐精度、画面清晰度与主图不裁切状态、字幕安全区校验与最终 MP4 路径。

## 失败与部分成功处理

- **本机缺少免费配音引擎且未提供自有录音（风格 A/B）**：严格阻断渲染并给出 `pip install edge-tts` 或放入 `assets/` 录音的清晰指引，绝不静默产出无声视频冒充有声课件；已生成的分镜大纲与 HTML 工程保留。
- **安全区、主图裁切或中文字体校验失败**：立即阻断渲染并输出具体越界项（如字幕压到底部 22% 区域），修复后重跑。
- **用户指定的 `--slide-image` 或 `--voice` 路径不存在**：中止对应渲染并明确指出缺失文件路径，不静默忽略。

## 确定性脚本与测试资产

- 风格模板：`templates/style-a-academy-course.yaml`、`templates/style-b-whiteboard-sketch.yaml`、`templates/style-c-news-flash.yaml`
- 主执行脚本：`scripts/run_ppt_course.py`
- 契约与自测：`skill.contract.yaml`、`tests/self-test.json`、`tests/self_test_check.py`、`tests/test_ppt_motion_course.py`
