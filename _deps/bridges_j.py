# -*- coding: utf-8 -*-
"""通道扫描（新口径）：只对**内联 JS 块**编号，用字母代号，插入新块不会连锁改号。

块代号：
  A 外观开机（L1010）      D 内容区 JSON（L1103，不执行）
  M 主体（L3132）          P 预览换端（L5630）
  E 环境条（L5676）        Q 问问面板（L5986）
  S 设置框（L6786）        T 桌宠宿主（L7433）
  U ＋菜单（L7964）

用法：python bridges_j.py          # 打印
      python bridges_j.py md       # 输出依赖表 §2.5 可直接粘贴的行
"""
import bisect
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.join(os.path.dirname(HERE), 'index.html')
text = open(P, 'rb').read().decode('utf-8')

starts = [0]
for m in re.finditer('\n', text):
    starts.append(m.end())


def line_of(pos):
    return bisect.bisect_right(starts, pos)


# ---------- 块：只给内联 JS 块发字母 ----------
LETTERS = ['A', 'M', 'P', 'E', 'Q', 'S', 'T', 'U', 'V', 'W', 'X', 'Y', 'Z']
blocks = []
li = 0
for m in re.finditer(r'<script([^>]*)>', text):
    attrs = m.group(1)
    e = text.find('</script>', m.end())
    if e < 0:
        e = len(text)
    if 'src=' in attrs:
        kind = 'external'
        label = 'ext'
    elif 'application/json' in attrs:
        kind = 'json'
        label = 'D'
    else:
        kind = 'js'
        label = LETTERS[li] if li < len(LETTERS) else '?'
        li += 1
    blocks.append({'label': label, 'kind': kind, 'start': m.end(), 'end': e,
                   'line': line_of(m.start()), 'bytes': len(text[m.end():e].encode('utf-8'))})


def blk_of(pos):
    for b in blocks:
        if b['start'] <= pos < b['end']:
            return b['label']
    return 'html'


if len(sys.argv) > 1 and sys.argv[1] == 'blocks':
    print('%-6s %-5s %-9s %8s' % ('代号', '类型', '起行', '字节'))
    for b in blocks:
        print('%-6s %-5s L%-8d %7d' % (b['label'], b['kind'], b['line'], b['bytes']))
    sys.exit()

# ---------- 通道 ----------
BR = re.compile(r'window(?:\.(\_\w+)|\[\s*[\'"]([_\w]+)[\'"]\s*\])')
defs, uses = {}, {}
for m in BR.finditer(text):
    name = m.group(1) or m.group(2)
    if not name or not name.startswith('_'):
        continue
    tail = text[m.end():m.end() + 6]
    is_def = bool(re.match(r'\s*=(?!=)', tail))
    d = {'blk': blk_of(m.start()), 'line': line_of(m.start())}
    (defs if is_def else uses).setdefault(name, []).append(d)

ORDER = {b['label']: i for i, b in enumerate(blocks)}
rows = []
for name in sorted(set(defs) | set(uses)):
    d_blks = sorted({x['blk'] for x in defs.get(name, [])}, key=lambda s: ORDER.get(s, 99))
    u_blks = sorted({x['blk'] for x in uses.get(name, [])}, key=lambda s: ORDER.get(s, 99))
    rows.append({'name': name, 'defined_in': d_blks, 'used_in': u_blks,
                 'def_lines': [x['line'] for x in defs.get(name, [])],
                 'use_count': len(uses.get(name, [])),
                 'use_lines': [x['line'] for x in uses.get(name, [])]})
rows.sort(key=lambda r: (-len(r['used_in']), -r['use_count'], r['name']))

json.dump(rows, open(os.path.join(HERE, 'bridges_j.json'), 'w', encoding='utf-8'),
          ensure_ascii=False, indent=1)

if len(sys.argv) > 1 and sys.argv[1] == 'md':
    for r in rows:
        d = ','.join(r['defined_in']) or '（无定义）'
        u = ', '.join(r['used_in']) or '（无人用）'
        print('| `%s` | %s | %s | %d |' % (r['name'], d, u, r['use_count']))
    sys.exit()

print('通道 %d 条（定义缺失 %d 条）' % (len(rows), sum(1 for r in rows if not r['defined_in'])))
for r in rows:
    print('%-22s 定义 %-8s 用 %-22s 次 %-3d 定义行 %s' % (
        r['name'], ','.join(r['defined_in']) or '无', ','.join(r['used_in']),
        r['use_count'], r['def_lines'][:3]))
