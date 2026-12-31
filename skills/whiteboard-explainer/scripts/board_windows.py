"""Region scheduling by whiteboard-explainer contributors (MIT).
Extracted from liangdabiao/whiteboard-explainer dfd4c0a, scripts/render_explainer.py.
No model loader, network client or program entry point. See assets/WHITEBOARD-LICENSE.txt.
"""
from __future__ import annotations

# 绘制预算：占音频总时长的比例，剩下的时间保留已完成画面（呼吸/收尾）
DRAW_BUDGET = 0.75
# 单个 region 窗口的最小秒数，太窄会让引擎装不下绘制量而 RuntimeError
MIN_WINDOW = 0.6
# 分配窗口时字符数 vs 面积 的权重（与引擎内置策略一致）
NARRATION_WEIGHT = 0.7


def normalize_box(region: dict) -> dict:
    """把单个 box 统一成 {ymin,xmin,ymax,xmax} 归一化 0-1000 字典。

    接受：box: {ymin,xmin,ymax,xmax} / [ymin,xmin,ymax,xmax] / box_2d。
    """
    box = region.get("box")
    if box is None:
        box = region.get("box_2d")
    if box is None:
        raise ValueError(f"region '{region.get('label')}' 缺少 box 或 box_2d")
    if isinstance(box, dict):
        keys = ("ymin", "xmin", "ymax", "xmax")
        missing = [k for k in keys if k not in box]
        if missing:
            raise ValueError(f"region '{region.get('label')}' box 缺字段: {missing}")
        return {k: int(box[k]) for k in keys}
    if isinstance(box, (list, tuple)) and len(box) == 4:
        ymin, xmin, ymax, xmax = [int(v) for v in box]
        return {"ymin": ymin, "xmin": xmin, "ymax": ymax, "xmax": xmax}
    raise ValueError(f"region '{region.get('label')}' box 格式无法识别: {box!r}")


def region_boxes(region: dict) -> list[dict]:
    """region 的 box 支持单个或数组，统一返回归一化 box 列表。"""
    box = region.get("box")
    raw = region.get("box_2d") if box is None else box
    if raw is None:
        raise ValueError(f"region '{region.get('label')}' 缺少 box 或 box_2d")
    items = raw if isinstance(raw, list) and raw and isinstance(raw[0], (dict, list, tuple)) else [raw]
    fake = {"label": region.get("label"), "box": items[0]}
    if len(items) > 1:
        return [normalize_box({"label": region.get("label"), "box": b}) for b in items]
    return [normalize_box(fake)]


def box_area(box: dict) -> int:
    return max((box["xmax"] - box["xmin"]) * (box["ymax"] - box["ymin"]), 1)


def _overlap(a: dict, b: dict) -> float:
    """两个 0-1000 归一化 box 的交叠面积（对 a 的占比）。"""
    ix = max(0, min(a["xmax"], b["xmax"]) - max(a["xmin"], b["xmin"]))
    iy = max(0, min(a["ymax"], b["ymax"]) - max(a["ymin"], b["ymin"]))
    return ix * iy / max(box_area(a), 1)


def build_windows(regions: list[dict], total: float) -> list[dict]:
    """给每个 region 算出 [start, end) 绘制窗口。

    - 有 cue（start/end，来自 build_narration 的真实时间戳）→ 精确档
    - 无 cue 且无 annotation 的纯图形 region → 并入与其空间重叠最大的
      cue 窗口，和那段讲解同时画出（图形属于那段话的一部分）
    - 全部无 cue → 按 annotation 字符数与面积加权估算窗口
    """
    cued = [r for r in regions if r.get("start") is not None and r.get("end") is not None]
    if cued:
        windows = []
        for r in sorted(cued, key=lambda x: float(x["start"])):
            windows.append({
                "boxes": region_boxes(r),
                "start": float(r["start"]),
                "end": float(r["end"]),
            })
        for r in regions:
            if r.get("start") is not None:
                continue
            boxes = region_boxes(r)
            best_w, best_score = None, 0.0
            for w in windows:
                for b in boxes:
                    for b2 in w["boxes"]:
                        score = _overlap(b, b2)
                        if score > best_score:
                            best_w, best_score = w, score
            (best_w or windows[-1])["boxes"].extend(boxes)
        return windows

    ordered = sorted(regions, key=lambda r: r.get("reveal_order", 10_000))
    chars = [len(str(r.get("annotation") or "").strip()) for r in ordered]
    areas = [sum(box_area(b) for b in region_boxes(r)) for r in ordered]
    total_chars, total_area = sum(chars), sum(areas)

    shares = []
    for c, a in zip(chars, areas):
        if total_chars:
            shares.append(NARRATION_WEIGHT * (c / total_chars)
                          + (1 - NARRATION_WEIGHT) * (a / total_area))
        else:
            shares.append(a / total_area)
    share_sum = sum(shares) or 1.0

    budget = DRAW_BUDGET * total
    windows, cursor = [], 0.0
    for region, share in zip(ordered, shares):
        duration = max(budget * share / share_sum, MIN_WINDOW)
        windows.append({
            "boxes": region_boxes(region),
            "start": round(cursor, 3),
            "end": round(cursor + duration, 3),
        })
        cursor += duration
    return windows
