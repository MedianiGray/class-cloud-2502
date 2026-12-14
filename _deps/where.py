# -*- coding: utf-8 -*-
r"""按名字定位：这件事在哪。

用法：
    python _deps\where.py applyLook           # 查一个名字
    python _deps\where.py cl_accent __PET     # 一次查多个

输出：块代号（A/D/M/P/E/Q/S/T/U）、行号、该行原文；末尾汇总「出现在哪几个块」，
这就是影响半径的初判。

块代号与《依赖表.md》§2 一致：
  A 外观 / D 内容区JSON / M 主体 / P 预览 / E 环境条
  Q 问问 / S 设置 / T 桌宠 / U ＋菜单
"""
import bisect
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.join(os.path.dirname(HERE), 'index.html')
text = open(P, 'rb').read().decode('utf-8')

starts = [0]
for m in re.finditer('\n', text):
    starts.append(m.end())
lines = text.split('\n')


def line_of(pos):
    return bisect.bisect_right(starts, pos)


LETTERS = ['A', 'M', 'P', 'E', 'Q', 'S', 'T', 'U', 'V', 'W', 'X', 'Y', 'Z']
blocks, li = [], 0
for m in re.finditer(r'<script([^>]*)>', text):
    attrs = m.group(1)
    e = text.find('</script', m.end())
    if e < 0:
        e = len(text)
    if 'src=' in attrs:
        label = 'ext'
    elif 'application/json' in attrs:
        label = 'D'
    else:
        label = LETTERS[li] if li < len(LETTERS) else '?'
        li += 1
    blocks.append((m.end(), e, label))


def blk_of(pos):
    for s, e, lab in blocks:
        if s <= pos < e:
            return lab
    return 'html'


if len(sys.argv) < 2:
    print(__doc__)
    sys.exit()

for name in sys.argv[1:]:
    pat = re.compile(r'(?<![.\w$])' + re.escape(name) + r'(?![\w$])')
    hits = []
    for m in pat.finditer(text):
        ln = line_of(m.start())
        hits.append((ln, blk_of(m.start()), lines[ln - 1].strip()))
    print('=== %s  (%d 处)' % (name, len(hits)))
    if not hits:
        print('    没有命中。名字拼错？或者它只在字符串里，试试带引号的部分关键字。')
        continue
    for ln, lab, src in hits:
        if len(src) > 118:
            src = src[:118] + '…'
        print('  %-4s L%-6d %s' % (lab, ln, src))
    seen = []
    for _, lab, _ in hits:
        if lab not in seen:
            seen.append(lab)
    print('  → 出现在块：%s（%d 块 / %d 处）' % (' '.join(seen), len(seen), len(hits)))
