---
name: whiteboard-explainer
version: "1.2.0"
author: aixiao-cut
display_name: 白板手绘科普
display_name_en: Whiteboard Explainer
description_zh: 把文案做成白板手绘科普风视频。讲到哪画到哪，图形描边、重点汉字逐笔写。
description_en: Write Chinese key phrases stroke by stroke and progressively draw a diagram for each spoken section.
description: 把文案做成白板手绘科普风视频。讲到哪画到哪，图形描边、重点汉字逐笔写。 第 02 关可直接调用。可通过 ppt-motion-course 进入，支持当前工程局部修改和个人风格，不负责发布。
---

# 白板手绘科普

> 用 whiteboard-explainer 做白板手绘科普：先确定目标。再安排时间。完成后打个勾。

## 使用范围

- 新稿默认按[逐稿创作](../../engine/directed_motion.md)走 `--direct`。先找适合演示的关系，按内容原创人物、场景和变化，决定何处逐笔写、画、擦或停留。保留板书的底色、字形与笔触偏好。每板句数随讲解调整。图标库只给旧工程复现，不能用笔记图标替代讲不清的内容。
- 以讲解分段为单位安排图形，再按笔顺画出板书重点。完整文案走旁白和字幕，标题、数字、拉丁字母与标点用排版字。中文笔顺数据覆盖 9,574 个汉字，缺字时报告并停止。只按已知排版位置绘制，不做照片文字识别。
- 讲解跟随实测分段或配套字幕。分段内各笔画按比例分配时间，不能声称每个字都与发音对齐。
- 分区计时来自 [whiteboard-explainer](https://github.com/liangdabiao/whiteboard-explainer) 的 MIT 代码。保留[原许可](assets/WHITEBOARD-LICENSE.txt)。套件独立绘制矢量路径，无需下载 CRAFT。笔顺来自 [Hanzi Writer Data](https://github.com/chanind/hanzi-writer-data) 2.0.1，提取中心线并合并为 [笔顺表](assets/medians.json)，修改说明在文件首行，保留[文鼎许可](assets/ARPHICPL.TXT)。

普通 PPT 动效课件走 ppt-motion-course。图片翻页课件走 image-flip-course。 仅根据制作要求判断，正文出现其他风格名也保留原稿。第 02 关三个入口可分别运行，混合编排另行确认。

## 改稿与个人风格

按板计算页码。经典版每板至多三段。字体修改标题和字幕，笔触修改手绘线条与关键字。自带截图替代该板首个简图，保留逐笔关键词。

独立创作的续改和保存见[逐稿创作](../../engine/directed_motion.md)。经典版沿用最近工程，用 `--from-project` 和 `--intent` 保留作用页，输出到新目录。支持改底色、重点色、字体、笔触，`--slide-image 2=截图.png` 只改第二页，`--voice` 整轨换录音。说“保存成我的专属风格，以后照这个出”时只传工程和保存原话。个人模板在套件外按名、按版本保存，不带旧稿、素材或路径。可另存为“海盐课堂”，更新同名追加版本，按名配新稿调用。模板找不到时核对名称，不改原样板。

## 经典版执行和验收

1. 从本轮附件和上下文取得必要输入。缺少讲稿或配套素材时只问缺项。默认 16:9 横屏，明确要竖屏时沿用 9:16。学员不必填写技术参数。
2. 依赖完整 aixiao-cut 的公共 engine、中文字体、FFmpeg、ffprobe 和 Playwright 自带 Chromium。将原话作为独立参数传入，冒号或换行后是正文。当前会话已有稿件则单独传 --text-file。为每个版本选新的空目录。
3. 先预览 OUTLINE.md、字幕与 index.html。用户认可预览或明确要求出片后，沿用原输入给新目录加 --render。讲解默认本机普通话逐段测时，录音优先，带字幕时校对文案。录音没有字幕时标注估算。不得擅自联网配音。
4. 要求换讲解声音时改用 --voice 和可选 --srt，改强调色时用 --accent 和对应色值。保留原版。检查 qa/qa-manifest.json、翻到最后一页并试听，交付本地 MP4 和可编辑工程。保留源稿、附件与分段信息。

```bash
python3 scripts/run_whiteboard_explainer.py --text-file lesson.txt --out preview --json
```

## 失败与部分成功处理

缺少字体、配音或渲染依赖，文案与字幕不符，素材损坏或布局校验失败时停止。说明失败在哪一步及可用的预览，保留原工程。预览和未通过校验的片段都不能充当成片。未经授权不付费、不上传、不覆盖。

[接口契约](skill.contract.yaml) · [模板](templates/style.yaml) · [绘制逻辑](templates/draw.js) · [编排脚本](scripts/planner.py) · [命令入口](scripts/run_whiteboard_explainer.py) · [自测](tests/self-test.json)
