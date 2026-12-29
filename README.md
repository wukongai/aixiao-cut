# aixiao-cut（爱小智剪 · AI 剪辑工作台）

> **1 套工作台套件 = 1 个工作台总控 Skill + 14 关专职子 Skill + 1 套五层确定性引擎**  
> 学员在第 01 关**一次性安装**，第 02–14 关直接按关卡 Skill 名点用，零重复安装、零私有路径、零密钥硬编码，随时可开源分发并无缝反哺完整视频工厂。

## 一、1 句话安装（学员第 01 关做一次即可）

在 WorkBuddy / Codex / Claude Code 中对 AI 说：

```text
请帮我安装开源剪辑工作台套件 `aixiao-cut`，进入仓库后运行 `install.sh`（先预览再安装），把总控 Skill 和当前所有关卡子 Skill 一次性装好，并告诉我已装好哪些 Skill 以及它们的目录结构。
```

或在终端运行（支持 `--dry-run` 预览）：

```bash
bash install.sh --dry-run
bash install.sh --apply
```

## 二、为什么是「真·工程化 Skill」而不是一段长提示词？

打开任意一个关卡目录（如 `skills/text-motion-card/`），都能直接看到工程化分层：

```text
aixiao-cut/
├── README.md                          # 套件说明与 14 关技能地图
├── install.sh                         # 一次安装，注册总控 + 全部子 Skill
├── engine/                            # 共享五层确定性底座（对齐 VideoFactory 契约）
│   ├── brief.py                       # ① 内容层：VideoBrief / 分页大纲模型
│   ├── registry.py                    # ② 模板注册层：自动汇聚 skills/*/templates/*.yaml
│   ├── assets.py                      # ③ 素材层：assets 优先读 / 字体检测 / BGM 合成 / TTS 探测
│   ├── safe_area.py                   # ④ 安全区硬校验（上≥15% / 下≥22% / 右≥15%）
│   ├── render.py                      # ④ 渲染层：HyperFrames + Pillow/FFmpeg 渲染桥接（默认 dry-run）
│   └── qa.py                          # ⑤ 质检层：3 眼自动验收 + qa-manifest.json
├── skills/                            # 一次安装、按名点用的 Skill 集合
│   ├── aixiao-cut/                    # ★ 工作台总控 Skill（路由调度 + 第 14 关收官）
│   ├── text-motion-card/              # 第 01 关：纯文字动效 + 纯 BGM（内置 3 套模板）
│   │   ├── SKILL.md
│   │   ├── skill.contract.yaml
│   │   ├── templates/                 # 暖白书单 / 暗黑冲击 / 极简快讯 YAML
│   │   ├── scripts/                   # 分页大纲 / 渲染 / 3 眼校验脚本
│   │   └── tests/                     # 本关回归测试
│   ├── ppt-motion-course/             # 第 02 关：PPT 与图文动效（内置 3 套模板 + 配音补图）
│   │   ├── SKILL.md
│   │   ├── skill.contract.yaml
│   │   ├── templates/                 # 浅米白微课 / 白板手绘 / 热点新闻 YAML
│   │   ├── scripts/                   # assets 优先读 / 缺图渲染 / 声画对齐脚本
│   │   └── tests/                     # 本关回归测试
│   └── video-case-auditor/            # 5-搜案例审片 & 第 11/12 关：爆款风格蒸馏与个人风格库
│       ├── SKILL.md
│       ├── skill.contract.yaml
│       ├── rules/                     # 关卡 4 层硬门槛 YAML + 不可迁移对标黑名单
│       ├── references/                # 4 层视觉 DNA 规范 + 个人视觉风格库合同
│       ├── scripts/                   # audit 审片 / profile 蒸馏 / library-index SHA-256 入库
│       └── tests/                     # 审片与蒸馏全链路回归测试
├── governance/                        # skill-engineering 脱敏 Mini 治理记录
└── tests/                             # 套件级集成测试
```

## 三、已上线 Skill 清单（逐关递增）

| 关号 | Skill 名称 | 视觉形态（管线分类） | 内置强反差风格 | 声音策略 | 状态 |
|---|---|---|---|---|---|
| 总控 | `aixiao-cut` | 工作台路由与模板注册表 | 自动汇聚全部子 Skill 模板 | 按子 Skill 路由 | ✅ v0.1 |
| 第 01 关 | `text-motion-card` | `text-motion`（纯文字动效） | 暖白书单治愈 / 暗黑冲击痛点 / 极简快讯清单 | 仅纯 BGM（严禁人声） | ✅ v0.1 |
| 第 02 关 | `ppt-motion-course` | `ppt-course`（PPT 与图文动效） | 浅米白学院微课 / 白板手绘科普 / 热点新闻图文快讯 | A/B 配音+字幕；C 纯 BGM 快切 | ✅ v0.1 |
| 5-搜案例 / 第 11–12 关 | `video-case-auditor` | 视觉审核 + 爆款风格蒸馏 | `audit` 4 层硬门槛审片 + 3 种微升级模式（A/B/C）+ `style-library-index.json` | FFmpeg 音轨分析 + 节奏提取 | ✅ v0.1 |
| 第 03–14 关 | 逐关递增 | 绘本 / MG / 录屏 / 空镜 / 卡点 / 口播 / 切片 / 蒸馏 / 风格库 / 数字人 / 工作台 | 跟随每关子 Skill | 跟随每关子 Skill | ⏳ 研发中 |

## 四、快速验证（开发者 / 主讲人）

```bash
# 查看自动汇聚的全部模板与子 Skill
python3 -m engine.registry --json

# 运行全套单元测试与集成测试
pytest -q
```
