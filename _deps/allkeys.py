# -*- coding: utf-8 -*-
import re, os
P = r'C:\Users\35342\Doubao\chats\2026-11-10\new-chat\班级云库门户\index.html'
t = open(P, 'rb').read().decode('utf-8')
pat = re.compile(r'(?:getItem|setItem|removeItem)\(\s*[\'"]([^\'"]+)[\'"]')
pat2 = re.compile(r'store\.(?:get|set|del)\(\s*[\'"]([^\'"]+)[\'"]')
ks = set(m.group(1) for m in pat.finditer(t)) | set(m.group(1) for m in pat2.finditer(t))
ks = sorted(ks)
print('total', len(ks))
for k in ks:
    print(' ', k)
print('--- 外链 script ---')
for m in re.finditer(r'<script[^>]*src="([^"]+)"[^>]*>', t):
    print(' ', m.group(1))
