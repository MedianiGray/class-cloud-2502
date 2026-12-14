# -*- coding: utf-8 -*-
"""把 store 定义之后的裸 localStorage 调用统一收敛到 store"""
import re, io, sys
P = r'C:\Users\35342\Doubao\chats\2026-11-10\new-chat\班级云库门户\index.html'
APPLY = len(sys.argv) > 1 and sys.argv[1] == 'apply'
s = io.open(P, 'rb').read().decode('utf-8')
lines = s.split('\n')

# 找 store 定义块结束行
start = None
for i, l in enumerate(lines):
    if l.startswith('const store = {'):
        j = i
        while '};' not in lines[j]:
            j += 1
        start = j + 1   # 0-based index，此后都可用 store
        break
print('store 定义结束于行', start + 1)

cnt = {'getItem': 0, 'setItem': 0, 'removeItem': 0}
for i in range(start, len(lines)):
    l = lines[i]
    if 'localStorage.' not in l:
        continue
    n0 = l
    l = re.sub(r'localStorage\.getItem\(', 'store.get(', l);  cnt['getItem'] += n0.count('localStorage.getItem(')
    l = re.sub(r'localStorage\.setItem\(', 'store.set(', l)
    cnt['setItem'] += n0.count('localStorage.setItem(')
    l = re.sub(r'localStorage\.removeItem\(', 'store.del(', l)
    cnt['removeItem'] += n0.count('localStorage.removeItem(')
    lines[i] = l

print('替换:', cnt)
left = [(i + 1, l.strip()[:90]) for i, l in enumerate(lines) if 'localStorage.' in l]
print('剩余 localStorage 引用', len(left), '处：')
for n, t in left:
    print('  L%-5d %s' % (n, t))

if APPLY:
    io.open(P, 'wb').write('\n'.join(lines).encode('utf-8'))
    print('WRITTEN')
else:
    print('DRY RUN')
