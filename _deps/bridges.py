# -*- coding: utf-8 -*-
"""第三层·通道：window.__xxx 跨块通道——谁定义、谁被谁用。

单文件里 8 个内联 <script> 各自封闭（除 blk3 是顶层），块与块之间只能靠
window.__xxx 传值。这张表是「改了一处会影响谁」里最硬的一半：
改一条通道，等于同时动 used_in 里的所有块；定义缺失的那条，是可能的死引用。

块号与《依赖表.md》一致：按 <script> 出现顺序编号，外部脚本（qrcode/jszip）也占号，
所以内联块是 blk0 / blk3 / blk4 / blk5 / blk6 / blk7 / blk8 / blk9。
"""
import bisect
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.join(os.path.dirname(HERE), 'index.html')
text = open(P, 'rb').read().decode('utf-8')

starts = [0]
for m in re.finditer('\n', text):
    starts.append(m.end())


def line_of(pos):
    return bisect.bisect_right(starts, pos)


# ---------- 块 ----------
blocks = []
for i, m in enumerate(re.finditer(r'<script[^>]*>', text)):
    tag = m.group(0)
    e = text.find('</script>', m.end())
    if e < 0:
        e = len(text)
    blocks.append({'i': i, 'kind': 'external' if 'src=' in tag else 'inline',
                   'start': m.end(), 'end': e})


def blk_of(pos):
    for b in blocks:
        if b['start'] <= pos < b['end']:
            return 'blk%d' % b['i']
    return 'html'


# ---------- 通道 ----------
# window.__x = ...   /   window["__x"] = ...
BR = re.compile(r'window(?:\.(\_\w+)|\[\s*[\'"]([_\w]+)[\'"]\s*\])')

defs = {}
uses = {}
for m in BR.finditer(text):
    name = m.group(1) or m.group(2)
    if not name or not name.startswith('_'):
        continue
    # 紧跟等号且不是 == / === / => 才算定义
    tail = text[m.end():m.end() + 6]
    is_def = bool(re.match(r'\s*=(?!=)', tail))
    d = {'blk': blk_of(m.start()), 'line': line_of(m.start())}
    (defs if is_def else uses).setdefault(name, []).append(d)

rows = []
for name in sorted(set(defs) | set(uses)):
    d_blks = sorted({x['blk'] for x in defs.get(name, [])},
                    key=lambda s: int(s[3:]) if s.startswith('blk') else 99)
    u_blks = sorted({x['blk'] for x in uses.get(name, [])},
                    key=lambda s: int(s[3:]) if s.startswith('blk') else 99)
    rows.append({
        'name': name,
        'defined_in': d_blks,
        'used_in': u_blks,
        'defs': [x['line'] for x in defs.get(name, [])][:6],
        'use_count': len(uses.get(name, [])),
        'use_lines': [x['line'] for x in uses.get(name, [])][:10],
    })

rows.sort(key=lambda r: (-len(r['used_in']), -r['use_count'], r['name']))
json.dump(rows, open(os.path.join(HERE, 'bridges.json'), 'w', encoding='utf-8'),
          ensure_ascii=False, indent=1)

print('通道 %d 条（定义缺失 %d 条）'
      % (len(rows), sum(1 for r in rows if not r['defined_in'])))
print('%-24s %-14s %-18s %s' % ('通道', '定义块', '使用块', '使用次数'))
for r in rows:
    print('%-24s %-14s %-18s %d' % (
        r['name'],
        ','.join(r['defined_in']) or '（无定义）',
        ','.join(r['used_in']),
        r['use_count']))
print()
print('=== 被 3 块以上使用的（改动会同时动半个文件）===')
for r in rows:
    if len(r['used_in']) >= 3:
        print('  %-20s 定义 %-10s → 用 %s'
              % (r['name'], ','.join(r['defined_in']) or '无',
                 ','.join(r['used_in'])))
print()
print('=== 只有使用、没有定义 ===')
for r in rows:
    if not r['defined_in']:
        print('  %-20s 使用块 %-12s 次数 %d 首行 L%d'
              % (r['name'], ','.join(r['used_in']), r['use_count'], r['use_lines'][0]))
