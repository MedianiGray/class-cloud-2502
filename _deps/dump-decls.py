# -*- coding: utf-8 -*-
"""列出 blk1 内所有顶层（2 空格缩进）声明与它们的字节范围"""
import re, io
P = r'C:\Users\35342\Doubao\chats\2026-11-10\new-chat\班级云库门户\index.html'
s = io.open(P, 'rb').read().decode('utf-8')
lines = s.split('\n')

# blk1 范围
start = end = None
idx = 0
for i, l in enumerate(lines):
    if re.match(r'\s*<script\b', l) and 'src=' not in l and '</script>' not in l:
        if idx == 1:
            start = i; break
        idx += 1
j = start
while '</script>' not in lines[j]:
    j += 1
end = j
print('blk1 L%d-L%d' % (start + 1, end + 1))

for i in range(start, end):
    l = lines[i]
    m = re.match(r'^  (?:const|var|let)\s+([A-Za-z_$][\w$]*)\s*(?:=|;)', l)
    if m:
        # 估体积：到下一个顶层声明或块尾
        k = i + 1
        while k < end and not re.match(r'^  (?:const|var|let)\s+[A-Za-z_$]', lines[k]) and not re.match(r'^  (?:function|/\*)', lines[k]):
            k += 1
        size = len('\n'.join(lines[i:k]).encode('utf-8'))
        print('L%-5d %-24s %7d B  %s' % (i + 1, m.group(1), size, l.strip()[:60]))
