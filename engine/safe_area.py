"""④ 安全区与视觉硬校验器（9:16 抖音 / 视频号 / 小红书通用标准）。

强制执行：
- 顶部安全留空 >= 15%（避开状态栏与顶栏，1080x1920 下 >= 288px）
- 底部安全留空 >= 22%（避开简介、标题与进度条，1080x1920 下 >= 422px）
- 右侧安全留空 >= 15%（避开点赞/评论/收藏/转发按钮区，1080x1920 下 >= 162px）
- 左侧安全留空 >= 6%（避开边缘裁切，1080x1920 下 >= 65px）
- 严禁任何测试水印
- 严禁中文字体缺失导致方块乱码
- 课件/图文主图必须完整展示不裁切（contain）
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

MIN_TOP_RATIO = 0.15
MIN_BOTTOM_RATIO = 0.22
MIN_RIGHT_RATIO = 0.15
MIN_LEFT_RATIO = 0.06
FORBIDDEN_WATERMARK_TERMS = (
    "本地渲染",
    "测试水印",
    "watermark",
    "demo only",
    "sample only",
    "hyperframes trial",
)


@dataclass(frozen=True)
class SafeBox:
    """安全区像素矩形（左上角为原点）。"""

    width: int
    height: int
    left: int
    top: int
    right: int
    bottom: int

    @property
    def safe_width(self) -> int:
        return self.right - self.left

    @property
    def safe_height(self) -> int:
        return self.bottom - self.top

    def to_dict(self) -> dict[str, int]:
        data = asdict(self)
        data["safe_width"] = self.safe_width
        data["safe_height"] = self.safe_height
        return data


def compute_safe_box(width: int, height: int, safe_area: dict[str, Any]) -> SafeBox:
    """计算画布内的合法安全区像素范围。"""
    top_ratio = float(safe_area.get("top_ratio", MIN_TOP_RATIO))
    bottom_ratio = float(safe_area.get("bottom_ratio", MIN_BOTTOM_RATIO))
    right_ratio = float(safe_area.get("right_ratio", MIN_RIGHT_RATIO))
    left_ratio = float(safe_area.get("left_ratio", MIN_LEFT_RATIO))
    return SafeBox(
        width=width,
        height=height,
        left=round(width * left_ratio),
        top=round(height * top_ratio),
        right=round(width * (1.0 - right_ratio)),
        bottom=round(height * (1.0 - bottom_ratio)),
    )


def validate_safe_area_config(
    *,
    canvas: dict[str, Any],
    safe_area: dict[str, Any],
    boxes: list[dict[str, Any]] | None = None,
    texts: list[str] | None = None,
    font_family: str | None = None,
    image_fit: str | None = None,
    max_chars_per_beat: int | None = None,
) -> dict[str, Any]:
    """执行确定性安全区与 3 眼视觉门禁校验。"""
    errors: list[str] = []
    warnings: list[str] = []

    width = int(canvas.get("width", 0))
    height = int(canvas.get("height", 0))
    if width <= 0 or height <= 0:
        errors.append("画布宽高必须为正整数。")
    elif round(width / height, 2) != round(9 / 16, 2):
        errors.append(f"画布比例不是 9:16 竖屏（当前 {width}x{height}）。")

    top_ratio = float(safe_area.get("top_ratio", 0.0))
    bottom_ratio = float(safe_area.get("bottom_ratio", 0.0))
    right_ratio = float(safe_area.get("right_ratio", 0.0))
    left_ratio = float(safe_area.get("left_ratio", 0.0))

    if top_ratio < MIN_TOP_RATIO:
        errors.append(f"顶部留空不足：{top_ratio:.0%} < {MIN_TOP_RATIO:.0%}，易被手机状态栏遮挡。")
    if bottom_ratio < MIN_BOTTOM_RATIO:
        errors.append(f"底部留空不足：{bottom_ratio:.0%} < {MIN_BOTTOM_RATIO:.0%}，易被底部简介和进度条遮挡。")
    if right_ratio < MIN_RIGHT_RATIO:
        errors.append(f"右侧留空不足：{right_ratio:.0%} < {MIN_RIGHT_RATIO:.0%}，易被点赞/评论按钮遮挡。")
    if left_ratio < MIN_LEFT_RATIO:
        errors.append(f"左侧留空不足：{left_ratio:.0%} < {MIN_LEFT_RATIO:.0%}，易被屏幕圆角裁切。")

    safe_box = compute_safe_box(max(width, 1), max(height, 1), safe_area)

    if boxes:
        for item in boxes:
            label = str(item.get("label", "element"))
            x = float(item.get("x", 0))
            y = float(item.get("y", 0))
            w = float(item.get("w", 0))
            h = float(item.get("h", 0))
            if x < safe_box.left:
                errors.append(f"元素 [{label}] 左边界 x={x:.0f} 越出安全区 left={safe_box.left}。")
            if y < safe_box.top:
                errors.append(f"元素 [{label}] 顶边界 y={y:.0f} 越出安全区 top={safe_box.top}。")
            if x + w > safe_box.right:
                errors.append(f"元素 [{label}] 右边界 {x + w:.0f} 侵入右侧按钮区 right={safe_box.right}。")
            if y + h > safe_box.bottom:
                errors.append(f"元素 [{label}] 底边界 {y + h:.0f} 侵入底部简介区 bottom={safe_box.bottom}。")

    if font_family is not None and not str(font_family).strip():
        errors.append("未检测到可用中文字体，存在口口口方块乱码风险。")

    if image_fit is not None and image_fit not in ("contain", "pad", "fit"):
        errors.append(f"主图缩放模式为 {image_fit}，可能导致课件文字被裁切，请改为 contain。")

    if texts:
        for idx, text in enumerate(texts, start=1):
            lowered = text.lower()
            for term in FORBIDDEN_WATERMARK_TERMS:
                if term in lowered:
                    errors.append(f"第 {idx} 页文案包含禁用测试水印词 '{term}'。")
            if max_chars_per_beat and len(text) > max_chars_per_beat:
                warnings.append(f"第 {idx} 页字数 {len(text)} 超过建议上限 {max_chars_per_beat}，建议精简拆页。")

    return {
        "passed": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "safe_box": safe_box.to_dict(),
    }
