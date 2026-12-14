# -*- coding: utf-8 -*-
"""把依赖表里残留的 blk 序号换成新字母代号（A/D/M/P/E/Q/S/T/U）。"""
import re

P = r"C:\Users\35342\Doubao\chats\2026-11-10\new-chat\班级云库门户\依赖表.md"
MAP = {'0': 'A', '1': 'D', '2': 'ext', '3': 'M', '4': 'P', '5': 'E',
       '6': 'Q', '7': 'S', '8': 'T', '9': 'U', '10': 'U'}

s = open(P, encoding='utf-8').read()
before = len(re.findall(r'blk\d+', s))


def repl(m):
    parts = m.group(1).split('/')
    return '/'.join(MAP.get(p, 'blk' + p) for p in parts)


s2 = re.sub(r'blk(\d+(?:/\d+)*)', repl, s)
after = len(re.findall(r'blk\d+', s2))
open(P, 'w', encoding='utf-8').write(s2)
print('blk 引用 %d -> %d' % (before, after))
