# -*- coding: utf-8 -*-
"""第三层：函数 → 操作的 DOM id → 所处视图，得到「改谁影响哪些页」"""
import re, json, os, bisect
from collections import defaultdict

P = r'C:\Users\35342\Doubao\chats\2026-11-10\new-chat\班级云库门户\index.html'
OUT = os.path.dirname(os.path.abspath(__file__))
text = open(P, 'rb').read().decode('utf-8')
lines = text.split('\n')
starts = [0]
for m in re.finditer('\n', text):
    starts.append(m.end())
def line_of(p): return bisect.bisect_right(starts, p)

D = json.load(open(os.path.join(OUT, 'deps.json'), encoding='utf-8'))
funcs = D['funcs']
for f in funcs:
    f['body'] = '\n'.join(lines[f['line']-1:f['endLine']])
    f['keys'] = sorted(set(re.findall(r'\bcl_[a-z0-9_]+\b', f['body'])))

# ---- 视图行范围 ----
vids = [v for v in D['views'] if v['id'].startswith('view-')]
vids.sort(key=lambda v: v['line'])
body_end_line = next((v['line'] for v in D['views'] if v['id'] == 'body-end'), len(lines))
for i, v in enumerate(vids):
    # 视图是 <section class="view" id="view-x"> … </section>
    end = len(lines)
    sec_start = v['line'] - 1
    depth = 0
    for j in range(sec_start, len(lines)):
        depth += len(re.findall(r'<section\b', lines[j]))
        depth -= len(re.findall(r'</section>', lines[j]))
        if depth <= 0 and j > sec_start:
            end = j + 1
            break
    v['end'] = end

# ---- 元素 id → 视图 ----
ids = []
for m in re.finditer(r'\sid="([A-Za-z][\w:.-]*)"', text):
    ln = line_of(m.start())
    owner = None
    for v in vids:
        if v['line'] <= ln <= v['end']:
            owner = v['id']; break
    ids.append((m.group(1), ln, owner or 'shell'))
id_owner = {}
for i, ln, o in ids:
    id_owner.setdefault(i, o)

# ---- 函数 → 操作的 id ----
REFID = re.compile(r'(?:getElementById\(\s*|querySelector\(\s*[\'"]#|\$\(\s*)[\'"]([A-Za-z][\w:.-]*)[\'"]')
for f in funcs:
    f['doms'] = sorted(set(REFID.findall(f['body'])))
    f['views'] = sorted(set(id_owner.get(d, 'unknown') for d in f['doms']))

# ---- 视图 → 函数 ----
vfuncs = defaultdict(list)
for f in funcs:
    for v in f['views']:
        if v.startswith('view-'):
            vfuncs[v].append({'fn': f['name'], 'line': f['line'], 'keys': f['keys']})

# ---- 视图 → 键 ----
vkeys = defaultdict(set)
for v, lst in vfuncs.items():
    for x in lst:
        for k in x['keys']:
            vkeys[v].add(k)

print('=== 视图 → 函数数 / 键 ===')
for v in vids:
    fl = vfuncs.get(v['id'], [])
    print(f"{v['id']:16s} L{v['line']:5d}-{v['end']:5d} funcs={len(fl):2d} keys={sorted(vkeys.get(v['id'], []))}")
    print('     ', [x['fn'] + '@' + str(x['line']) for x in fl][:12])

print()
print('=== 高影响函数（操作 2 个以上视图）===')
rows = []
for f in funcs:
    vs = [v for v in f['views'] if v.startswith('view-')]
    if len(vs) >= 2:
        rows.append((len(vs), f['name'], f['line'], vs, f['keys']))
for n, name, ln, vs, ks in sorted(rows, reverse=True)[:20]:
    print(f"{name:22s} L{ln:5d} views={vs} keys={ks}")

json.dump({'vfuncs': {k: v for k, v in vfuncs.items()},
           'vkeys': {k: sorted(v) for k, v in vkeys.items()},
           'views': vids,
           'highImpact': [{'n': n, 'fn': name, 'line': ln, 'views': vs, 'keys': ks} for n, name, ln, vs, ks in sorted(rows, reverse=True)]},
          open(os.path.join(OUT, 'affinity.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
