"""① 内容层：统一 VideoBrief / SlideBeat 契约与分页大纲生成器。

与 VideoFactory 的 video-brief/v1 保持字段兼容，同时支持零基础学员直接粘贴短文案。
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class SlideBeat:
    """时间轴上的单个画面卡片（一页/一拍）。"""

    index: int
    role: str  # hook / point / summary / cover / news_card
    headline: str
    body: str = ""
    highlight: str = ""
    strike_text: str = ""
    badge: str = ""
    narration: str = ""
    duration_sec: float = 3.2
    start_sec: float = 0.0
    image_path: str | None = None
    image_source: str = "auto_card"  # user_asset / auto_card / whiteboard_svg / none
    image_prompt: str = ""

    @property
    def beat_id(self) -> str:
        return f"beat-{self.index:02d}"

    @property
    def end_sec(self) -> float:
        return round(self.start_sec + self.duration_sec, 3)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["id"] = self.beat_id
        data["end_sec"] = self.end_sec
        return data


@dataclass
class VideoBrief:
    """统一视频内容原料包（兼容 video-brief/v1）。"""

    schema_version: str = "ai-editing-brief/v1"
    title: str = ""
    skill: str = ""
    template_id: str = ""
    source_text: str = ""
    audio_mode: str = "bgm_only"  # bgm_only / voiceover_with_bgm / voiceover_only
    beats: list[SlideBeat] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def total_duration_sec(self) -> float:
        if not self.beats:
            return 0.0
        return round(self.beats[-1].end_sec, 3)

    def recompute_timeline(self) -> None:
        """根据每页 duration_sec 顺序重算 start_sec，保证连续无重叠。"""
        cursor = 0.0
        for idx, beat in enumerate(self.beats, start=1):
            beat.index = idx
            beat.start_sec = round(cursor, 3)
            beat.duration_sec = round(max(float(beat.duration_sec), 0.5), 3)
            cursor += beat.duration_sec

    def to_dict(self) -> dict[str, Any]:
        self.recompute_timeline()
        return {
            "schema_version": self.schema_version,
            "title": self.title,
            "skill": self.skill,
            "template_id": self.template_id,
            "source_text": self.source_text,
            "audio_mode": self.audio_mode,
            "total_duration_sec": self.total_duration_sec,
            "beats": [b.to_dict() for b in self.beats],
            "metadata": self.metadata,
        }

    def to_markdown_outline(self) -> str:
        """导出给学员一眼看懂并确认的分页/分镜大纲。"""
        self.recompute_timeline()
        lines = [
            f"# 分镜大纲确认｜{self.title or '未命名视频'}",
            "",
            f"- **调用 Skill**：`{self.skill}`",
            f"- **风格模板**：`{self.template_id}`",
            f"- **声音模式**：`{self.audio_mode}`",
            f"- **预计总时长**：`{self.total_duration_sec:.1f}s`（共 `{len(self.beats)}` 页）",
            "",
            "| 页码 | 时间段 | 角色 | 主画面文案 | 高亮词 / 划掉词 | 素材来源 |",
            "|---|---|---|---|---|---|",
        ]
        for b in self.beats:
            emphasis = " / ".join(x for x in [b.highlight, f"~~{b.strike_text}~~" if b.strike_text else ""] if x) or "—"
            text_cell = f"{b.badge} {b.headline}".strip()
            if b.body:
                text_cell += f"：{b.body}"
            lines.append(
                f"| {b.index:02d} | {b.start_sec:.1f}s–{b.end_sec:.1f}s | {b.role} | "
                f"{text_cell.replace('|', '｜')} | {emphasis} | {b.image_source} |"
            )
        lines.extend(["", "> 请核对以上分页与重点词；确认无误后回复「确认，开始渲染」。", ""])
        return "\n".join(lines)

    def save(self, out_dir: Path) -> tuple[Path, Path]:
        out_dir.mkdir(parents=True, exist_ok=True)
        json_path = out_dir / "brief.json"
        md_path = out_dir / "OUTLINE.md"
        json_path.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        md_path.write_text(self.to_markdown_outline(), encoding="utf-8")
        return json_path, md_path

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "VideoBrief":
        beats: list[SlideBeat] = []
        for idx, raw in enumerate(data.get("beats", []), start=1):
            beats.append(
                SlideBeat(
                    index=int(raw.get("index", idx)),
                    role=str(raw.get("role", "point")),
                    headline=str(raw.get("headline", "")).strip(),
                    body=str(raw.get("body", "")).strip(),
                    highlight=str(raw.get("highlight", "")).strip(),
                    strike_text=str(raw.get("strike_text", "")).strip(),
                    badge=str(raw.get("badge", "")).strip(),
                    narration=str(raw.get("narration", "")).strip(),
                    duration_sec=float(raw.get("duration_sec", 3.2)),
                    start_sec=float(raw.get("start_sec", 0.0)),
                    image_path=raw.get("image_path"),
                    image_source=str(raw.get("image_source", "auto_card")),
                    image_prompt=str(raw.get("image_prompt", "")).strip(),
                )
            )
        brief = cls(
            schema_version=str(data.get("schema_version", "ai-editing-brief/v1")),
            title=str(data.get("title", "")).strip(),
            skill=str(data.get("skill", "")).strip(),
            template_id=str(data.get("template_id", "")).strip(),
            source_text=str(data.get("source_text", "")).strip(),
            audio_mode=str(data.get("audio_mode", "bgm_only")),
            beats=beats,
            metadata=dict(data.get("metadata", {})),
        )
        brief.recompute_timeline()
        return brief


def split_raw_copy(text: str) -> list[str]:
    """把学员粘贴的中文短文案拆成干净的语义片段。"""
    cleaned = text.strip()
    if not cleaned:
        raise ValueError("文案不能为空，请先粘贴 40–150 字文案。")
    raw_lines = [line.strip() for line in cleaned.splitlines() if line.strip()]
    segments: list[str] = []
    for line in raw_lines:
        # 保留按行编号的条目；如果是长段落则按句末标点切分
        if re.match(r"^(?:[0-9]+[、.．]|[一二三四五六七八九十]+[、.．]|第[一二三四五六七八九十0-9]+)", line):
            segments.append(line)
        elif len(line) > 28:
            parts = [p.strip() for p in re.split(r"(?<=[。！？!?；;])", line) if p.strip()]
            segments.extend(parts)
        else:
            segments.append(line)
    return [s for s in segments if s]


def extract_emphasis(sentence: str) -> tuple[str, str]:
    """自动识别句子里最值得标红高亮或划掉对比的关键词。"""
    strike = ""
    highlight = ""
    # 识别「别/不要/不是 X，要/而是 Y」反认知结构
    contrast = re.search(r"(?:别靠|别再|别|不要|不是)([^，,。！？]{2,8})[，,]\s*(?:要造|要|而是)([^，,。！？]{2,8})", sentence)
    if contrast:
        raw_strike = contrast.group(1).strip()
        # 去掉尾部泛动词，保留最锋利的 2-4 字误区词（如「出租时间赚钱」->「出租时间」）
        raw_strike = re.sub(r"(?:赚钱|工作|挣钱|做事|消耗)$", "", raw_strike) or raw_strike
        strike = raw_strike
        highlight = contrast.group(2).strip()
        return highlight, strike

    # 识别书名号或引号关键词
    quoted = re.search(r"[《「“]([^》」”]{2,10})[》」”]", sentence)
    if quoted:
        highlight = quoted.group(1).strip()
        return highlight, strike

    # 兜底提取后半句核心短语
    clauses = [c.strip("，,。！？：: ") for c in re.split(r"[，,。！？：:]", sentence) if c.strip("，,。！？：: ")]
    if clauses:
        tail = clauses[-1]
        highlight = tail[:6] if len(tail) > 8 else tail
    return highlight, strike
