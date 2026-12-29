# aixiao-cut（爱小智剪）｜Mini 治理与边界契约记录（脱敏版）

> 本文档为 `aixiao-cut` 套件及首批 3 个 Skill（`aixiao-cut`、`text-motion-card`、`ppt-motion-course`）的公开脱敏治理事实源，不含私人路径、凭证或私有媒体资产。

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
