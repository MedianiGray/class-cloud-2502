# -*- coding: utf-8 -*-
"""补丁后静态自检：残留旧名 / 新名落位 / 结构配平"""
import re, io
P = r'C:\Users\35342\Doubao\chats\2026-11-10\new-chat\班级云库门户\index.html'
s = io.open(P, 'rb').read().decode('utf-8')

checks = [
    # (标签, 正则, 期望次数)
    ('残留 function paint()',        r'function paint\(\)', 0),
    ('残留裸调 paint(',             r'(?<![.\w$>)])paint\(', 0),
    ('残留 = paint;',               r'=\s*paint\s*;', 0),
    ('残留 setTimeout(paint,',      r'setTimeout\(paint,', 0),
    ('残留 function open()',        r'function open\(\)', 0),
    ('残留 function close()',       r'function close\(\)', 0),
    ('残留 localStorage 裸调',       r'localStorage\.(get|set)Item', None),
    ('paintSeatCard 定义',          r'function paintSeatCard\(', 1),
    ('paintEnvBar 定义',            r'function paintEnvBar\(', 1),
    ('openSettings 定义',           r'function openSettings\(', 1),
    ('closeSettings 定义',          r'function closeSettings\(', 1),
    ('openPlusMenu 定义',           r'function openPlusMenu\(', 1),
    ('closePlusMenu 定义',          r'function closePlusMenu\(', 1),
    ('__APPLY_LOOK',                r'__APPLY_LOOK', 8),
    ('__PET_HOSTS',                 r'__PET_HOSTS', 3),
    ('petHosts 定义',               r'function petHosts\(', 2),
    ('store.set 调用',              r'\bstore\.set\(', None),
    ('store.get 调用',              r'\bstore\.get\(', None),
]
print('%-30s %6s %6s' % ('检查项', '实际', '期望'))
bad = 0
for label, pat, exp in checks:
    n = len(re.findall(pat, s))
    ok = (exp is None) or (n == exp)
    if not ok: bad += 1
    print('%-30s %6d %6s %s' % (label, n, exp if exp is not None else '-', '' if ok else '  <<< BAD'))

# 结构配平：<script>/</script>、<style>/</style>
for t in ('script', 'style'):
    o = len(re.findall(r'<%s\b' % t, s)); c = len(re.findall(r'</%s>' % t, s))
    print('%s 标签配对 %d/%d %s' % (t, o, c, '' if o == c else '  <<< BAD'))
    if o != c: bad += 1

# 大括号/圆括号粗配平（跳过字符串与注释）
def strip_js(t):
    t = re.sub(r'/\*.*?\*/', '', t, flags=re.S)
    t = re.sub(r'//[^\n]*', '', t)
    t = re.sub(r'"(?:\\.|[^"\\])*"', '""', t)
    t = re.sub(r"'(?:\\.|[^'\\])*'", "''", t)
    return t
js = strip_js(re.sub(r'<style[\s\S]*?</style>', '', s))
for a, b, name in (('{', '}', '花括号'), ('(', ')', '圆括号'), ('[', ']', '方括号')):
    d = js.count(a) - js.count(b)
    print('%s %s %+d %s' % (name, a, d, '' if d == 0 else '  <<< 检查'))
    if d != 0: bad += 1

print('---')
print('bad:', bad)
