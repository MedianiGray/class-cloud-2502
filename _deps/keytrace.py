# -*- coding: utf-8 -*-
import re, json, os, bisect
P = r'C:\Users\35342\Doubao\chats\2026-11-10\new-chat\班级云库门户\index.html'
OUT = os.path.dirname(os.path.abspath(__file__))
text = open(P, 'rb').read().decode('utf-8')
lines = text.split('\n')
starts = [0]
for m in re.finditer('\n', text):
    starts.append(m.end())
def line_of(p): return bisect.bisect_right(starts, p)
D = json.load(open(os.path.join(OUT, 'deps.json'), encoding='utf-8'))

print('=== blocks ===')
for b in D['blocks']:
    if b['kind'] == 'external':
        print(f"blk{b['i']} EXTERNAL {b['startLine']}")
        continue
    head = lines[b['startLine']-1][:90].strip()
    print(f"blk{b['i']} L{b['startLine']}-{b['endLine']} {b['bytes']}B iife={b['iife']} | {head}")

print()
print('=== keys trace ===')
for k in sorted(D['keys']):
    print(f"-- {k}")
    for m in re.finditer(r'\b' + re.escape(k) + r'\b', text):
        ln = line_of(m.start())
        s = lines[ln-1].strip()
        if len(s) > 110: s = s[:110] + '…'
        print(f"   L{ln}: {s}")
