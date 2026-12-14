# -*- coding: utf-8 -*-
import io, os
p = r'C:\Users\35342\Doubao\chats\2026-11-10\new-chat\班级云库门户\.gitignore'
s = open(p, 'rb').read().decode('utf-8')
out = []
in_head = in_theirs = False
for line in s.split('\n'):
    if line.startswith('<<<<<<< '):
        in_head = True; continue
    if line.startswith('=======') and in_head:
        in_head = False; in_theirs = True; continue
    if line.startswith('>>>>>>> '):
        in_theirs = False; continue
    out.append(line)
txt = '\n'.join(out)
if not txt.endswith('\n'):
    txt += '\n'
open(p, 'wb').write(txt.encode('utf-8'))
print(repr(txt[-160:]))
