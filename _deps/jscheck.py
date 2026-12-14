# -*- coding: utf-8 -*-
"""抽出所有内联 <script> 块，写盘后用 node --check 逐块验证语法"""
import re, io, os, subprocess, sys

P = r'C:\Users\35342\Doubao\chats\2026-11-10\new-chat\班级云库门户\index.html'
OUT = r'C:\Users\35342\Doubao\chats\2026-11-10\new-chat\班级云库门户\_deps\jsblk'
if not os.path.isdir(OUT):
    os.makedirs(OUT)
s = io.open(P, 'rb').read().decode('utf-8')

blocks = []
for m in re.finditer(r'<script\b([^>]*)>([\s\S]*?)</script>', s):
    attrs, body = m.group(1), m.group(2)
    if re.search(r'\bsrc\s*=', attrs):
        continue
    mt = re.search(r'''type\s*=\s*["']([^"']+)''', attrs)
    if mt and not re.search(r'javascript|module', mt.group(1), re.I):
        print('跳过非 JS 块 type=%s（不参与语法检查）' % mt.group(1))
        continue
    line = s[:m.start()].count('\n') + 1
    blocks.append((line, body))

print('内联脚本块:', len(blocks))
bad = 0
env = dict(os.environ, PYTHONIOENCODING='utf-8')
for idx, (line, body) in enumerate(blocks):
    f = os.path.join(OUT, 'blk%d.js' % idx)
    io.open(f, 'wb').write(body.encode('utf-8'))
    r = subprocess.run(['node', '--check', f], capture_output=True, text=True, encoding='utf-8', errors='replace')
    ok = r.returncode == 0
    print('blk%-2d 起 L%-5d %7d B  %s' % (idx, line, len(body.encode('utf-8')), 'OK' if ok else 'FAIL'))
    if not ok:
        bad += 1
        print((r.stderr or '').strip()[:800])
print('---')
print('bad blocks:', bad)
