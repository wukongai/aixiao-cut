"""② 模板注册层：自动扫描 skills/*/templates/*.yaml 并汇聚为统一目录。

遵循 VideoFactory ADR（分类=管线 / 模板=风格 / 属性=节奏），
同时让每个关卡子 Skill 自包含其专属模板，不破坏教学直观度。
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from engine import SKILLS_ROOT

REQUIRED_TEMPLATE_KEYS = (
    "id",
    "skill",
    "category",
    "style_code",
    "display_name",
    "canvas",
    "safe_area",
    "palette",
    "typography",
    "audio",
)


@dataclass(frozen=True)
class TemplateSpec:
    """已校验的模板规格记录。"""

    id: str
    skill: str
    category: str
    style_code: str
    display_name: str
    path: Path
    data: dict[str, Any]

    def summary(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "skill": self.skill,
            "category": self.category,
            "style_code": self.style_code,
            "display_name": self.display_name,
            "rhythm": self.data.get("rhythm", ""),
            "audio_mode": self.data.get("audio", {}).get("mode", ""),
            "relative_path": self.path.relative_to(SKILLS_ROOT.parent).as_posix()
            if self.path.is_relative_to(SKILLS_ROOT.parent)
            else self.path.name,
        }


def load_template_file(path: Path) -> TemplateSpec:
    """读取并校验单个模板 YAML。"""
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"模板必须是 YAML 映射对象: {path}")
    missing = [key for key in REQUIRED_TEMPLATE_KEYS if key not in raw]
    if missing:
        raise ValueError(f"模板 {path.name} 缺少必填字段: {', '.join(missing)}")
    return TemplateSpec(
        id=str(raw["id"]).strip(),
        skill=str(raw["skill"]).strip(),
        category=str(raw["category"]).strip(),
        style_code=str(raw["style_code"]).strip().upper(),
        display_name=str(raw["display_name"]).strip(),
        path=path.resolve(),
        data=raw,
    )


def discover_templates(skills_root: Path = SKILLS_ROOT) -> list[TemplateSpec]:
    """自动扫描 skills/*/templates/*.yaml，返回去重且有序的模板列表。"""
    specs: list[TemplateSpec] = []
    seen_ids: set[str] = set()
    if not skills_root.is_dir():
        return specs
    for yaml_path in sorted(skills_root.glob("*/templates/*.yaml")):
        spec = load_template_file(yaml_path)
        if spec.id in seen_ids:
            raise ValueError(f"模板 id 重复: {spec.id} ({yaml_path})")
        seen_ids.add(spec.id)
        specs.append(spec)
    return specs


def discover_skills(skills_root: Path = SKILLS_ROOT) -> list[dict[str, Any]]:
    """列出工作台下全部已注册 Skill（含总控与各关子 Skill）。"""
    items: list[dict[str, Any]] = []
    if not skills_root.is_dir():
        return items
    templates = discover_templates(skills_root)
    by_skill: dict[str, list[dict[str, Any]]] = {}
    for spec in templates:
        by_skill.setdefault(spec.skill, []).append(spec.summary())

    for skill_dir in sorted(skills_root.iterdir()):
        skill_md = skill_dir / "SKILL.md"
        if not skill_dir.is_dir() or not skill_md.is_file():
            continue
        name = skill_dir.name
        items.append(
            {
                "name": name,
                "has_contract": (skill_dir / "skill.contract.yaml").is_file(),
                "has_scripts": (skill_dir / "scripts").is_dir(),
                "has_tests": (skill_dir / "tests").is_dir(),
                "templates": by_skill.get(name, []),
            }
        )
    return items


def resolve_template(
    selector: str,
    *,
    skill: str | None = None,
    skills_root: Path = SKILLS_ROOT,
) -> TemplateSpec:
    """支持按模板 ID、风格码（A/B/C）或中文关键词解析模板。"""
    query = selector.strip().lower()
    candidates = discover_templates(skills_root)
    if skill:
        candidates = [c for c in candidates if c.skill == skill]
    if not candidates:
        raise ValueError(f"未找到任何可用模板（skill={skill or 'all'}）。")

    query = re.sub(r"[\s`【】《》「」“”]", "", query).removesuffix("模板")
    if not query:
        raise ValueError("请提供风格名")
    if not skill and query in {"白板手绘科普风","热点新闻图文快讯风"}:
        owner = "whiteboard-explainer" if query=="白板手绘科普风" else "image-flip-course"
        candidates = [c for c in candidates if c.skill == owner] or candidates
    for exact in (True, False):
        hits = []
        for spec in candidates:
            names = [spec.id, spec.style_code, spec.display_name, *spec.data.get("aliases", [])]
            found = query in {re.sub(r"\s", "", str(n).lower()) for n in names}
            matches = found if exact else query in spec.display_name.lower()
            if matches:
                hits.append(spec)
        if len(hits) == 1:
            return hits[0]
        if len(hits) > 1:
            raise ValueError("请明确选择风格 " + " / ".join(t.display_name for t in hits))

    available = ", ".join(f"{c.style_code}:{c.id}({c.display_name})" for c in candidates)
    raise ValueError(f"未匹配到模板 '{selector}'。可选模板: {available}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="查询 aixiao-cut 统一模板与子 Skill 注册表")
    parser.add_argument("--skill", help="仅筛选指定子 Skill 的模板")
    parser.add_argument("--json", action="store_true", help="输出机器可读 JSON")
    args = parser.parse_args(argv)

    skills = discover_skills()
    templates = discover_templates()
    if args.skill:
        templates = [t for t in templates if t.skill == args.skill]
        skills = [s for s in skills if s["name"] == args.skill]

    payload = {
        "skills": skills,
        "templates": [t.summary() for t in templates],
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"已注册 Skill: {len(skills)} 个；已汇聚模板: {len(templates)} 套")
        for t in templates:
            print(f"  - [{t.skill}] 风格 {t.style_code} | {t.display_name} ({t.id}) | 声音: {t.data['audio']['mode']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
