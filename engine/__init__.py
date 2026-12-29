"""aixiao-cut（爱小智剪 · AI 剪辑工作台）共享五层确定性引擎。

与 VideoFactory 五层架构保持契约同构：
1. brief    -> 内容层（VideoBrief / SlideBeat / 分页大纲）
2. registry -> 模板层（自动扫描 skills/*/templates/*.yaml）
3. assets   -> 素材层（assets 优先读取 / 字体探测 / 免费 BGM 与 TTS）
4. safe_area + render -> 编排与渲染层（手机安全区硬校验 / HyperFrames + FFmpeg）
5. qa       -> 质检层（3 眼自动验收 + qa-manifest.json）
"""

from __future__ import annotations

from pathlib import Path

WORKBENCH_ROOT = Path(__file__).resolve().parent.parent
SKILLS_ROOT = WORKBENCH_ROOT / "skills"

__all__ = ["WORKBENCH_ROOT", "SKILLS_ROOT"]
