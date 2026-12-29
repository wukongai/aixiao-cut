# 个人视觉风格库目录与索引合同（同构 CWF 个人文风库）

本合同完全同构 `cwf-personal-writing-style` 的个人文风库治理规范，用于第 11/12 关《爆款风格蒸馏》《搭建个人风格库》及下游剪辑 Skill 消费。

## 目录约定（用户私有目录，通用 Skill 零私有数据）

```text
<authorized_visual_style_library_root>/
├── style-library-index.json   # 唯一机器索引（schema_version: aixiao-cut-visual-style-library/v1）
├── profiles/                  # 4 层视频视觉 DNA JSON（visual-profile.json）
└── themes/                    # 独立 Theme Token JSON（供 HyperFrames / Remotion / VideoFactory 渲染）
```

所有路径字段（`profile_path`、`theme_token_path`、可选 `preview_path`）必须为相对于根目录的 POSIX 相对路径，严禁绝对路径、`..` 父目录跳转、盘符或跨出根目录的软链接。

## `style-library-index.json` 13 项必填字段

顶层精确包含：`schema_version`（固定 `"aixiao-cut-visual-style-library/v1"`）、`library_id`、`updated_at`（`YYYY-MM-DD`）、`default_policy`（固定 `"explicit_selection_or_none"`）、`entries`。

每条视觉风格卡必须包含以下 13 个必填字段（可选 `theme_sha256`、`preview_path`、`updated_at`）：

1. `profile_id`（与 `version` 组合唯一）
2. `display_name`
3. `version`（如 `v1`）
4. `mode`（`personal` 或 `public_benchmark_distill`）
5. `status`（`personal` 允许 `draft` / `confirmed` / `archived`；`public_benchmark_distill` 允许 `draft` / `research_trial` / `archived`；未经人工确认只允许 `draft`，绝不默认激活）
6. `applicable_stages`（非空去重数组，如 `["01-纯文字动效", "11-爆款风格蒸馏"]`）
7. `target_templates_compatibility`（`{compatible, incompatible, notes}`，互斥且可调用状态时 `compatible` 非空）
8. `profile_path`（相对 POSIX 路径）
9. `theme_token_path`（相对 POSIX 路径）
10. `content_sha256`（`profile_path` 规范化 JSON 的 64 位小写 SHA-256，校验防漂移）
11. `summary`（风格要点摘要，不含原片台词隐私）
12. `transfer_redlines`（负迁移防抄袭红线数组；可调用状态至少 2 条）
13. `limitations`（适用条件、不可迁移边界与待验证范围）
