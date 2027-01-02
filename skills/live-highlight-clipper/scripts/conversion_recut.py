#!/usr/bin/env python3
"""Compile Agent-selected transcript ranges into a source-grounded edit list. No media IO."""
import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

STRUCTURES = ('audience-pain', 'product-decision', 'offer-comparison', 'demo-showcase-ip')
FIELDS = ('product', 'audience', 'buying_reason', 'product_evidence')
TIMECODE = r'(\d{2,}):([0-5]\d):([0-5]\d)[,.](\d{3})'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def line(value, field):
    require(isinstance(value, str) and value.strip() and len(value.splitlines()) == 1 and "\x00" not in value,
            f'{field} 应为非空单行文本')
    return value.strip()


def milliseconds(seconds):
    require(type(seconds) in (float, int) and 0 <= seconds < 10**8 and math.isfinite(seconds),
            '缺少有效的原片时间码')
    return round(seconds * 1000)


def clock(t):
    seconds, ms = divmod(t, 1000)
    minutes, sec = divmod(seconds, 60)
    hour, minute = divmod(minutes, 60)
    return f'{hour:02}:{minute:02}:{sec:02},{ms:03}'


def read_srt(text):
    def to_ms(h, m, s, ms):
        return ((int(h) * 60 + int(m)) * 60 + int(s)) * 1000 + int(ms)

    for block in re.split(r'\n[ \t]*\n+', text.strip()):
        lines = block.splitlines()
        require(len(lines) >= 3 and lines[0].strip().isdigit(), 'SRT 行号或时间码缺失')
        match = re.fullmatch(TIMECODE + r'\s*-->\s*' + TIMECODE, lines[1].strip())
        require(match, '无法解析 SRT 时间码')
        nums = match.groups()
        yield int(lines[0]), to_ms(*nums[:4]), to_ms(*nums[4:]), ' '.join(lines[2:])


def read_run(text):
    items = json.loads(text)
    require(isinstance(items, list), '请使用整场的过程/转写.json')
    for row in items:
        require(isinstance(row, dict), '转写行格式错误')
        yield row.get('i'), milliseconds(row.get('a')), milliseconds(row.get('b')), row.get('s')


def load_source(args):
    if args.run:
        manifest = json.loads((args.run / '输入.json').read_text(encoding='utf-8-sig'))
        require(isinstance(manifest, dict) and isinstance(manifest.get('media'), dict),
                '缺少原片媒体清单')
        filename = line(manifest.get('input'), 'input')
        digest = line(manifest.get('sha256'), 'sha256')
        require(re.fullmatch('[a-fA-F0-9]{64}', digest), '缺少原片指纹')
        limit = milliseconds(manifest['media'].get('seconds'))
        head = dict(clock='original', source=filename, declared_sha256=digest, source_duration_ms=limit)
        path = args.run / '过程' / '转写.json'
    else:
        path = args.srt
        head = dict(clock='clip_local', source=path.name)
        limit = None
    text = path.read_text(encoding='utf-8-sig')
    head['source_id'] = hashlib.sha256((json.dumps(head, sort_keys=True) + '\n' + text).encode()).hexdigest()
    rows = {}
    last_end = 0
    for i, a, b, s in (read_run(text) if args.run else read_srt(text)):
        require(type(i) is int and i > 0 and (not rows or i == next(reversed(rows)) + 1),
                f'行号缺失或重复，请先复核第 {i} 行')
        require(last_end <= a < b and (limit is None or b <= limit), f'第 {i} 行时间重叠、倒置或越界')
        rows[i] = dict(row=i, source_ms=[a, b], text=line(s, f'第 {i} 行原话'))
        last_end = b
    require(rows, '缺少带时间码的转写')
    return dict(head, row_count=len(rows)), rows


def span(value, rows):
    require(isinstance(value, list) and len(value) == 2
            and all(type(i) is int and i in rows for i in value) and value[0] <= value[1],
            f'无效行号范围 {value}')
    return value


def contains(outer, inner):
    return outer[0] <= inner[0] and inner[1] <= outer[1]


def check_keys(data, allowed):
    require(isinstance(data, dict), '需要 JSON 对象')
    extra = set(data) - set(allowed)
    require(not extra, f'未允许的字段 {sorted(extra)}，原话和时间只能取自转写')


def compile_edits(head, rows, plan):
    check_keys(plan, (*FIELDS, 'source_id', 'structure_id', 'windows', 'must_keep', 'exclude',
                      'cuts', 'pending'))
    require(plan.get('source_id') == head['source_id'], '来源不匹配或转写已变动，请重新检查行号')
    require(plan.get('structure_id') in STRUCTURES, '需要选择一种已支持的成交结构')
    brief = {f: line(plan.get(f), f) for f in FIELDS}
    for field in ('windows', 'must_keep', 'exclude', 'cuts', 'pending'):
        require(isinstance(plan.get(field), list), f'缺少列表 {field}')
    for field in ('windows', 'must_keep', 'exclude'):
        for pair in plan[field]:
            span(pair, rows)
    require(plan['windows'] and plan['cuts'], '需有同款商品范围和选段')
    pending = [line(s, 'pending') for s in plan['pending']]
    used, edits, subtitles, overlay = set(), [], [], []
    at = 0
    for n, cut in enumerate(plan['cuts'], 1):
        check_keys(cut, ('rows', 'why', 'proof', 'editor_caption'))
        pair = span(cut.get('rows'), rows)
        lo, hi = pair
        require(any(contains(w, pair) for w in plan['windows']), f'第 {n} 段超出同款商品范围')
        require(all(hi < a or lo > b for a, b in plan['exclude']), f'第 {n} 段命中了排除行')
        a, b = rows[lo]['source_ms'][0], rows[hi]['source_ms'][1]
        edit = dict(order=n, rows=pair, why=line(cut.get('why'), 'why'),
                    source_ms=[a, b], timeline_ms=[at, at+b-a])
        if 'proof' in cut:
            edit['proof'] = line(cut['proof'], '画面证据')
        if 'editor_caption' in cut:
            overlay.append(dict(order=n, text=line(cut['editor_caption'], 'editor_caption')))
        for i in range(lo, hi+1):
            require(i not in used, f'原片行 {i} 重复使用')
            used.add(i)
            subtitles.append(dict(rows[i], order=n,
                                  timeline_ms=[at+t-a for t in rows[i]['source_ms']]))
        edits.append(edit)
        at += b-a
    for group in plan['must_keep']:
        require(any(contains(e['rows'], group) for e in edits), f'必须整组保留原话 {group}')
    require(any('proof' in e for e in edits), '缺少可定位的成交证据')
    return dict(head, schema_version='conversion-recut/v1', status='needs_media_review',
                structure_id=plan['structure_id'], **brief, windows=plan['windows'],
                must_keep=plan['must_keep'], exclude=plan['exclude'], edits=edits,
                subtitles=subtitles, editor_captions=overlay, pending=pending, duration_ms=at)


def interval(pair):
    return ' – '.join(map(clock, pair))


def range_text(pair):
    lo, hi = pair
    return f'第 {lo} 行' if lo == hi else f'第 {lo}–{hi} 行'


def render_sheet(result):
    source_label = '整场' if result['clock'] == 'original' else '初剪'
    keep = '、'.join(map(range_text, result['must_keep'])) or '无'
    skip = '、'.join(map(range_text, result['exclude'])) or '无'
    origin = '整场原片' if result['clock'] == 'original' else '初剪本地时间，不能用于整场回放'
    lines = ['# 成交剪辑单', '', f"**{result['product']}** · {result['audience']} · {result['structure_id']}",
             '', f"购买理由　{result['buying_reason']}", '', f"同款依据　{result['product_evidence']}",
             '', f"来源　{result['source']}（{origin}） · 净剪 {result['duration_ms']/1000:.3f} 秒",
             '', '仅供剪辑复核。先核对源文件、原声、说话人、否定和实物，再交给视觉导演。']
    for edit in result['edits']:
        n = edit['order']
        lines.extend(['', f"## {n}　{edit['why']}", '',
                      f"{source_label}{range_text(edit['rows'])}　{interval(edit['source_ms'])} → 净剪 {interval(edit['timeline_ms'])}", ''])
        lines.extend(f"> {sub['row']}　{sub['text']}" for sub in result['subtitles'] if sub['order'] == n)
        if 'proof' in edit:
            lines.extend(['', '证据　' + edit['proof']])
    lines.extend(['', '## 编辑字幕建议（不进入原声或逐字字幕）', ''])
    lines.extend([f"- 第 {x['order']} 段　{x['text']}" for x in result['editor_captions']] or ['无'])
    lines.extend(['', '## 核对与待补', '', f"- 整组保留 {keep}　排除 {skip}"])
    lines.extend('- ' + item for item in result['pending'])
    return '\n'.join(lines) + '\n'


def export(result, folder):
    srt = '\n'.join(f"{i}\n{clock(sub['timeline_ms'][0])} --> {clock(sub['timeline_ms'][1])}\n"
                    f"{sub['text']}\n" for i, sub in enumerate(result['subtitles'], 1))
    outputs = {'recut.json': json.dumps(result, ensure_ascii=False, indent=2) + '\n',
               '成交剪辑单.md': render_sheet(result), 'clean.srt': srt}
    require(not folder.exists(), '输出目录已存在，请换新目录')
    folder.mkdir(parents=True, exist_ok=False)
    for name, content in outputs.items():
        with (folder / name).open('x', encoding='utf-8') as out:
            out.write(content)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--run', type=Path, help='live-highlight-clipper 运行目录')
    source.add_argument('--srt', type=Path, help='初剪 SRT，时间仅相对同名视频')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--inspect', action='store_true', help='获取来源标识，按需查看行号范围')
    mode.add_argument('--plan', type=Path, help='Agent 选段 JSON')
    parser.add_argument('--rows', type=int, nargs=2, metavar=('FIRST', 'LAST'))
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--check', action='store_true', help='只校验并打印剪辑单，默认')
    action.add_argument('--apply', action='store_true', help='只向新目录写剪辑单及重排字幕')
    parser.add_argument('--output-dir', type=Path)
    args = parser.parse_args()
    if (args.rows and not args.inspect) or (args.inspect and args.apply) or args.apply != bool(args.output_dir):
        parser.error('--rows 配 --inspect，--apply 与 --output-dir 必须一同配 --plan')
    head, rows = load_source(args)
    if args.inspect:
        result = head
        if args.rows:
            a, b = span(args.rows, rows)
            result['rows'] = [rows[i] for i in range(a, b+1)]
    else:
        result = compile_edits(head, rows, json.loads(args.plan.read_text(encoding='utf-8-sig')))
        if args.apply:
            export(result, args.output_dir)
            result = dict(status=result['status'], duration_ms=result['duration_ms'],
                          output_dir=str(args.output_dir))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError) as error:
        print(f'未交付剪辑单。{error}', file=sys.stderr)
        sys.exit(2)
