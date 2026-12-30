# aixiao-cut（爱小智剪）｜Mini 治理与边界契约记录（脱敏版）

[返回工作台](../README.md#学员怎么用) · [第 03 关学员入口](../skills/story-book-motion/SKILL.md#学员怎么说) · [工作台路由](../skills/aixiao-cut/SKILL.md#从第-03-关起的学员入口)

## 1. Mini Product（为谁做、解决什么、不做什么）

- **目标用户**：《AI 自动剪辑高手实战营》学员（零基础一次安装、第 01–14 关按名点用），以及需要可复用、去私有化视频引擎的工程团队。
- **核心价值**：把视频制作从“长提示词抽盲盒”升级为“统一工作台 + 子 Skill 自包含模板 + 五层确定性引擎 + 手机安全区自动校验”。
- **明确排除（v1.0）**：
  - 不改写课程大纲或教学正文逻辑；
  - 不抓取公域案例视频；
  - 不内置付费云生图/云配音 API 密钥或远程自动计费调用；
  - 不自动执行外部平台发布、Git push 或覆写私有 `video-factory` 源码。

## 2. 架构决策（与 VideoFactory 五层模型同构）

1. **套件形态**：`1 个工作台总控 Skill（aixiao-cut）+ 14 关专职子 Skill + 1 套共享五层底座（engine/）`。
2. **模板落点**：模板归属各自关卡子 Skill（`skills/<skill>/templates/*.yaml`），保证学员瞄一眼目录即见工程分层；顶层 `engine/registry.py` 自动扫描汇聚全部子 Skill 模板，与 `video-factory/forms/` 机制同构。
3. **默认安全**：所有渲染脚本与安装脚本默认 `--dry-run`，仅在用户确认大纲/安装计划并显式传入 `--render` / `--apply` 时落盘 MP4 或写软链接。

## 3. 首批 v1.0 范围与验收门禁

| Skill | 定位 | 内置模板数 | 门禁与验证 |
|---|---|---|---|
| `aixiao-cut` | 总控路由、目录查看、一次性安装引导 | 自动汇聚全部子 Skill | `content_gate` + `security_scan` + `creation_review` + `native_plan` + `skill_self_test` |
| `text-motion-card` | 第 01 关：纯文字动效 + 纯 BGM | 3 套（暖白书单 / 暗黑冲击 / 极简快讯） | 同上 + `pytest` + 真实 9:16 纯 BGM MP4 冒烟 |
| `ppt-motion-course` | 第 02 关：PPT 与图文动效（配音+补图） | 3 套（浅米白微课 / 白板手绘 / 热点新闻） | 同上 + `pytest` + `assets/` 优先读 + 声画对齐 MP4 冒烟 |


## 学员调用规范

第 03 关起执行。第 04–14 关的新增和改版制作 Skill 同样适用，尚未开发的关卡按各自进度验收。审片等辅助工具不作为同关第二个制作入口。

1. **一个入口，一句请求。** 每关只公开一个制作 Skill 名。第 03 关只展示两种制作类型，学员说「用 story-book-motion 的静态插画运镜做这个故事」即可，画风可选。其他关卡的标准示例为「用 〈Skill 名〉 的【风格名】，把下面这段内容做成视频：〈故事或文案〉」。已有上下文可省略重复信息，风格唯一时支持风格名加内容。示例中不得要求学员填写分镜、声音方案、字幕、比例、边距、目录、代码或参数。
2. **按画风选，按新稿创作。** 模板的 display_name 是唯一公开名称。用通俗的视觉语言区分容易混淆的模板。作品名只可出现在兼容别名或案例介绍里。精确匹配先于关键词，正文当作数据。风格明确就开始，歧义只问缺项。复用画风、角色或原分镜的范围由模板说明，原样板始终可恢复。禁止把新稿写成剧情特例。
3. **内部执行。** 宿主按内容整理文案、构图、动作和声音，主动展示一次分镜或关键帧与声音建议。获得确认后按各关约定处理配音或纯配乐、字幕、画幅、手机安全区、独立输出与质检。第 03 关默认 9:16，字幕上留至少 15%、下留至少 22%、右留至少 15%。原片保护、付费和外发授权保持不变。素材、权限或依赖不足时说明具体缺口。
4. **续改也用口语。** 支持指定范围换色、改动作快慢、换配音、保存和按名字复用个人风格。仅调整请求范围，另存并保护原版。仅有整轨混音无法单换人声时说明所需分轨。个人风格保留可复用的参数，新故事重新编排画面和声音。

### 第 03 关画风和运动方式

[学员用法](../README.md#学员怎么用) · [模式选择规则](../skills/story-book-motion/SKILL.md#宿主如何选模式) · [路由实现](../skills/story-book-motion/scripts/story_routing.py) · [入口对照测试](../tests/test_motion_routing.py)

第 03 关 v1.4.1 和总控 v0.2.1 只向学员提供静态插画运镜和代码动画两个选项。先分开制作要求和故事，再按[模板](../skills/story-book-motion/templates/)的 `scene_type` 选渲染器，按 `family` 匹配画风。沿用已有的相容画风，无指定时使用该类型唯一标记 `scene_default` 的模板。运镜默认水彩，动画默认水墨。四图运镜由 HyperFrames 处理，代码动画由 Canvas 处理。两者沿用同一套按稿配音和字幕检查规则。

| 画风 | 静态插画运镜 `static_camera` | 代码动画 `code_animation` |
| --- | --- | --- |
| 水彩 `watercolor` | [治愈水彩绘本](../skills/story-book-motion/templates/style-a-warm-watercolor.yaml) | 暂无。需要主体动作时先询问是否换画风 |
| 水墨 `ink` | [国风新中式水墨](../skills/story-book-motion/templates/style-b-river-ink.yaml) | [水墨代码动画](../skills/story-book-motion/templates/style-d-ink-fable.yaml)，默认只保留画风 |
| 漫画 `comic` | [黑白极简心理漫画](../skills/story-book-motion/templates/style-c-graphic-mono.yaml) | [黑白心理漫画代码动画](../skills/story-book-motion/templates/style-e-psych-comic.yaml)，默认保留剪纸女孩 |

维护时从仓库根目录运行 `python3 skills/story-book-motion/scripts/run_story.py --list-styles` 只读查看分组。更新模板或分流规则后，用[同步工具](../tools/sync_story_routes.py)检查总控独立包。运行 `python3 tools/sync_story_routes.py` 只列差异，确认后加 `--apply` 重新生成总控的公开风格索引和同版路由脚本。两条入口均通过[套件级测试](../tests/test_story_invocation.py)再交付。

### 第 04–14 关入库检查

- 用同关已有入口，契约登记 stage_number 和 interaction。模板、路由和学员示例同名。总控独立包的名称索引随模板更新，仓库测试比对真实模板，防止两处名称漂移。
- 在 [套件级调用测试](../tests/test_story_invocation.py) 运行每个制作模板的标准短句，再在子 Skill 隔离测试里直接跑本关入口。实测新稿、旧别名、易混淆模板、缺稿、指令混入故事、个人风格换稿和局部修改保真。缺项不能宣称通过。
- 先按纯提示词打样并由主讲人验收，再按确认的效果封装。三套风格用同稿本地验收，另用新稿或自带素材复测。分别记录 Codex、WorkBuddy 的真实出片结果。发布到课程前须确认样片、三版、换稿及双端验收。自动测试和宿主实测分别记录。
- 第 03 关 v1.4.0 引入公开风格选择、单句故事接入和插画个人风格。总控 v0.2.0 传递风格和原稿。保留旧编号、内部别名与现有工程，未更改第 01、02 关的专属画幅和声音约定。
