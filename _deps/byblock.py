# -*- coding: utf-8 -*-
import json, os, collections
OUT = os.path.dirname(os.path.abspath(__file__))
D = json.load(open(os.path.join(OUT, 'deps.json'), encoding='utf-8'))
g = collections.defaultdict(list)
for f in D['funcs']:
    g[f['script']].append(f)
for b in sorted(g):
    fs = sorted(g[b], key=lambda x: x['line'])
    print(f'--- blk{b}  ({len(fs)} funcs) ---')
    print('   ' + ', '.join(f"{x['name']}@{x['line']}" for x in fs))
