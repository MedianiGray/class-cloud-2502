# -*- coding: utf-8 -*-
"""第二层：函数↔键↔视图 的有向图，以及每组重复函数的分叉差异"""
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

# 函数体切片（用行号还原）
for f in funcs:
    seg = '\n'.join(lines[f['line']-1:f['endLine']])
    f['body'] = seg
    f['keys'] = sorted(set(re.findall(r'\bcl_[a-z0-9_]+\b', seg)))
    f['keyLits'] = sorted(set(re.findall(r'[\'"](cl_[a-z0-9_]+)[\'"]', seg)))
    f['ids'] = sorted(set(re.findall(r'[\'"](view-[a-z0-9-]+|pet-[a-z0-9-]+)[\'"]', seg)))

names = [f['name'] for f in funcs]
nameset = set(names)

for f in funcs:
    body = f['body']
    callees = set()
    for n in nameset:
        if n == f['name']: continue
        if re.search(r'(?<![\w$.])' + re.escape(n) + r'\s*\(', body):
            callees.add(n)
    f['callees'] = sorted(callees)

index = defaultdict(list)
for i, f in enumerate(funcs):
    for n in f['callees']:
        index[n].append(f['name'])

# ---------- 重复组差异 ----------
dupdetail = []
for name, lst in D['dupFuncs'].items():
    rows = []
    for it in lst:
        # 找到同起点函数
        f = next((x for x in funcs if x['name'] == name and x['line'] == it['line']), None)
        if not f: continue
        rows.append({
            'line': f['line'], 'endLine': f['endLine'], 'script': f['script'], 'chars': f['chars'],
            'keys': f['keys'], 'callees': f['callees'], 'ids': f['ids'],
            'callers': sorted(set(index[name])),
            'head': (lines[f['line']-1] or '').strip()[:100],
        })
    allkeys = sorted(set(k for r in rows for k in r['keys']))
    shared = sorted(set(rows[0]['keys']) & set(rows[1]['keys'])) if len(rows) > 1 else []
    only = []
    if len(rows) > 1:
        for r in rows:
            diff = sorted(set(r['keys']) - set(shared))
            if diff: only.append({'line': r['line'], 'keys': diff})
    dupdetail.append({'name': name, 'n': len(rows), 'rows': rows, 'allKeys': allkeys,
                      'sharedKeys': shared, 'onlyKeys': only})

# ---------- 键全图 ----------
keymap = defaultdict(lambda: {'read': [], 'write': [], 'del': [], 'funcs': [], 'views': []})
for f in funcs:
    for k in f['keys']:
        keymap[k]['funcs'].append({'fn': f['name'], 'line': f['line'], 'script': f['script'],
                                   'callees': f['callees']})
for k, v in D['keys'].items():
    keymap[k]['read'] = sorted(set(v['read']))
    keymap[k]['write'] = sorted(set(v['write']))
    keymap[k]['del'] = sorted(set(v['del']))
    keymap[k]['rawRefs'] = len(v['ref'])

# ---------- 视图 ----------
views = [v for v in D['views'] if v['id'].startswith('view-')]
for v in views:
    v['funcs'] = sorted(set(f['name'] for f in funcs if v['id'] in f['ids'] or ("'" + v['id'] + "'") in f['body']))

out = {
    'dupdetail': dupdetail,
    'keymap': {k: v for k, v in sorted(keymap.items())},
    'views': views,
    'callIndex': {k: sorted(set(v)) for k, v in sorted(index.items())},
}
json.dump(out, open(os.path.join(OUT, 'graph.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

print('=== 重复组 ===')
for d in dupdetail:
    print(f"[{d['name']}] x{d['n']} 共享键{len(d['sharedKeys'])}")
    for r in d['rows']:
        print(f"   L{r['line']}-{r['endLine']} blk{r['script']} {r['chars']}B keys={r['keys']} callers={r['callers'][:4]}")
    if d['onlyKeys']:
        for o in d['onlyKeys']:
            print(f"   仅 L{o['line']} 有: {o['keys']}")
print()
print('=== 键 ===')
for k, v in sorted(keymap.items()):
    print(f"{k:24s} R{len(v['read']):2d} W{len(v['write']):2d} funcs={len(set(x['fn'] for x in v['funcs']))} {[x['fn'] for x in v['funcs']][:6]}")
print()
print('=== 视图 ===', len(views))
for v in views:
    print(f"{v['id']:18s} L{v['line']:5d} funcs={v['funcs']}")
