---
name: image-flip-course
version: "1.2.0"
author: aixiao-cut
display_name: 图片翻页课件
display_name_en: Image Flip Course
description_zh: 用学员提供的图片和讲稿做图片翻页课件，依照讲解和实图安排翻页，支持原竖屏热点新闻图文快讯风。
description_en: Frame real images to match each spoken point with narration or make a vertical news montage.
description: 用学员提供的图片和讲稿做图片翻页课件，依照讲解和实图安排翻页，支持原竖屏热点新闻图文快讯风。 第 02 关可直接调用。可通过 ppt-motion-course 进入，支持当前工程局部修改和个人风格，不负责发布。
---

# 图片翻页课件

> 用 image-flip-course 把这些图片和讲稿做成翻页课件。

## 使用范围

新稿默认按[逐稿创作](../../engine/directed_motion.md)走 `--direct`。至少两张不同实图。先看实图确定焦点、拍摄顺序和文案对应。用户有指定顺序就遵守。可跨句停留、局部观察、匹配构图转场、对比或回看。何时翻、怎么翻由本稿决定。竖屏上方居中放纯照片，标题、要点与字幕置下方。保留画风并检查细节没有被错误裁切。

- 图片翻页图文默认配音讲解。说“纯配乐快讯”只切声音，保留翻页、配图、字幕，不读取人声。改回讲解时可带新录音。旧名热点新闻图文快讯风单独点用才走原快切。
- 经典版宿主从正文提取短标题和要点，用 `--title` 设置固定标题。可用 `--notes` 传与图片同序的要点数组，每图可选 label、hint、nameEn、credit 和 diagram。只使用已知来源。示意图只接受由 d 和可选 stroke、fill 组成的路径数组。未提供时按文案自动排版，不要求学员制作说明文件。笔触调整进度线。

- 复现经典翻页时，用学员给的配图文件夹和文案。接收 PNG、JPEG 和 WebP，按文件名数字自然排序，至少两张。图片等比装入纸页，整页可看清。以讲解分段为主，配图多于分段时按总时长均分。页均不足 0.65 秒时停下说明。
- 热点新闻图文快讯风使用原来的竖屏配乐快切。可带图片，无图时生成图文卡。此风格不支持讲解工程改页。只有文案且未指定快讯时，提示提供图片，不能偷偷改成快讯。
- 更换图片时另存素材版本并保留原文件名序号。核对页数、首末页、排序和最终音轨。

普通 PPT 动效课件走 ppt-motion-course。白板手绘科普风走 whiteboard-explainer。 仅根据制作要求判断，正文出现其他风格名也保留原稿。第 02 关三个入口可分别运行，混合编排另行确认。

## 改稿与个人风格

独立创作的续改和保存见[逐稿创作](../../engine/directed_motion.md)。经典版沿用最近工程，用 `--from-project` 和 `--intent` 保留作用页，输出到新目录。支持改底色、重点色、字体、笔触，`--slide-image 2=截图.png` 只改第二页，`--voice` 整轨换录音。说“保存成我的专属风格，以后照这个出”时只传工程和保存原话。个人模板在套件外按名、按版本保存，不带旧稿、素材或路径。可另存为“海盐课堂”，更新同名追加版本，按名配新稿调用。模板找不到时核对名称，不改原样板。

## 经典版执行和验收

1. 从本轮附件和上下文取得必要输入。缺少讲稿或配套素材时只问缺项。默认 9:16，上方居中纯图，下方放标题、讲解要点和字幕。指定横屏时左图右文。学员不必填写技术参数。
2. 依赖完整 aixiao-cut 的公共 engine、中文字体、FFmpeg、ffprobe 和 Playwright 自带 Chromium。将原话作为独立参数传入，冒号或换行后是正文。当前会话已有稿件则单独传 --text-file。为每个版本选新的空目录。
3. 先预览 OUTLINE.md、字幕与 index.html。用户认可预览或明确要求出片后，沿用原输入给新目录加 --render。讲解默认本机普通话逐段测时，录音优先，带字幕时校对文案。录音没有字幕时标注估算。不得擅自联网配音。
4. 要求换讲解声音时改用 --voice 和可选 --srt，改强调色时用 --accent 和对应色值。保留原版。检查 qa/qa-manifest.json、翻到最后一页并试听，交付本地 MP4 和可编辑工程。保留源稿、附件与分段信息。

```bash
python3 scripts/run_image_flip_course.py --text-file lesson.txt --assets-dir pictures --out preview --json
```

## 失败与部分成功处理

缺少字体、配音或渲染依赖，文案与字幕不符，素材损坏或布局校验失败时停止。说明失败在哪一步及可用的预览，保留原工程。预览和未通过校验的片段都不能充当成片。未经授权不付费、不上传、不覆盖。

[接口契约](skill.contract.yaml) · [模板](templates/style.yaml) · [绘制逻辑](templates/draw.js) · [编排脚本](scripts/planner.py) · [命令入口](scripts/run_image_flip_course.py) · [自测](tests/self-test.json)
