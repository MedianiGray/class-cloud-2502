# -*- coding: utf-8 -*-
"""第 2 步：内容出结构。21 张表搬进 <head> 的 JSON 块，脚本只解析 + 取别名"""
import re, io, json, os, sys

P = r'C:\Users\35342\Doubao\chats\2026-11-10\new-chat\班级云库门户\index.html'
D = r'C:\Users\35342\Doubao\chats\2026-11-10\new-chat\班级云库门户\_deps\data'
APPLY = len(sys.argv) > 1 and sys.argv[1] == 'apply'

NAMES = ['GATE_CODE','LAST_SYNC','KDOC','MEMBERS','SHARED','ROOT','OFFICERS','PORTALS',
         'RESOURCES','VPN_ENTRY','RES_ST','REPOS','TEMPLATES','NOTICES','NOTICE_STATE',
         'LEDGER_TPLS','ARCHIVE_DIRS','HANDOVER','AI_SERVICES','AI_GROUPS','AI_SITES']

def expr_of(lines, start_idx, eq_col):
    """从 start_idx 行 eq_col 后扫描到深度 0 的分号，返回 (原文, 结束行 index)"""
    buf = []
    i, col = start_idx, eq_col
    depth = 0
    in_s = None; esc = False; line_c = False; blk_c = False
    while i < len(lines):
        line = lines[i]
        while col < len(line):
            ch = line[col]
            nxt = line[col + 1] if col + 1 < len(line) else ''
            if line_c: break
            if blk_c:
                if ch == '*' and nxt == '/': blk_c = False; col += 1
                col += 1; continue
            if in_s:
                if esc: esc = False
                elif ch == '\\': esc = True
                elif ch == in_s: in_s = None
                buf.append(ch); col += 1; continue
            if ch in '"\'`': in_s = ch; buf.append(ch); col += 1; continue
            if ch == '/' and nxt == '/': line_c = True; break
            if ch == '/' and nxt == '*': blk_c = True; col += 2; continue
            if ch in '([{': depth += 1
            elif ch in ')]}': depth -= 1
            elif ch == ';' and depth == 0:
                return ''.join(buf).strip(), i
            buf.append(ch); col += 1
        buf.append('\n'); line_c = False
        i += 1; col = 0
    return ''.join(buf).strip(), i
KEY = {
    'GATE_CODE':'gateCode', 'LAST_SYNC':'lastSync', 'KDOC':'kdoc',
    'MEMBERS':'members', 'SHARED':'shared', 'ROOT':'root',
    'OFFICERS':'officers', 'PORTALS':'portals', 'RESOURCES':'resources',
    'VPN_ENTRY':'vpnEntry', 'RES_ST':'resSt', 'REPOS':'repos',
    'TEMPLATES':'templates', 'NOTICES':'notices', 'NOTICE_STATE':'noticeState',
    'LEDGER_TPLS':'ledgerTpls', 'ARCHIVE_DIRS':'archiveDirs', 'HANDOVER':'handover',
    'AI_SERVICES':'aiServices', 'AI_GROUPS':'aiGroups', 'AI_SITES':'aiSites',
}

lines = io.open(P, 'rb').read().decode('utf-8').split('\n')
before_bytes = len('\n'.join(lines).encode('utf-8'))

# 定位每个定义块
blocks = []
for name in NAMES:
    hit = None
    for i, l in enumerate(lines):
        if re.match(r'^const\s+%s\s*=' % name, l):
            hit = i
    eq = lines[hit].index('=')
    expr, endi = expr_of(lines, hit, eq + 1)
    blocks.append((name, hit, endi))

# 组装 JSON（值直接取 node 求值后的结果，保证语义一致）
data = {}
for name, a, b in blocks:
    with io.open(os.path.join(D, name + '.json'), 'rb') as fh:
        data[KEY[name]] = json.loads(fh.read().decode('utf-8'))

blob = json.dumps(data, ensure_ascii=False, indent=2)
if '</script' in blob.lower():
    print('!! JSON 里含 </script，必须转义'); sys.exit(1)

print('JSON 体积 %d B，键 %d 个' % (len(blob.encode('utf-8')), len(data)))
for name, a, b in blocks:
    print('  %-14s L%-5d-%-5d -> %-12s %6d B' % (name, a + 1, b + 1, KEY[name],
          len(json.dumps(data[KEY[name]], ensure_ascii=False).encode('utf-8'))))

# 别名段
alias = [
'/* 内容区：名册 / 资料 / 模板 / 通知 / 分工 / 归档目录 / AI 站点都放在 <head> 的',
'   <script id="site-data" type="application/json"> 里。<这里只解析并取别名——',
'   内容再怎么涨，也不动页面结构；要改内容，只改那一块 JSON。 */',
'const DATA = (function(){',
'  var el = document.getElementById("site-data");',
'  if (!el) { console.error("[site-data] 缺失，页面数据为空"); return {}; }',
'  try { return JSON.parse(el.textContent); }',
'  catch (e) { console.error("[site-data] JSON 解析失败", e); return {}; }',
'})();',
'window.__DATA = DATA;',
]
ARR = {'members','officers','portals','resources','repos','templates','notices',
       'ledgerTpls','archiveDirs','handover','aiServices','aiSites'}
STR = {'gateCode','lastSync','kdoc','vpnEntry'}
for name in NAMES:
    k = KEY[name]
    dv = '[]' if k in ARR else ('""' if k in STR else '{}')
    alias.append('const %s = DATA.%s || %s;' % (name, k, dv))

# 从后往前：删块，最后一个（GATE_CODE 在最前）换成别名段
blocks_sorted = sorted(blocks, key=lambda x: x[1])
for name, a, b in reversed(blocks_sorted):
    del lines[a:b + 1]
# 所有块都在 GATE_CODE 之后，删完 GATE_CODE 位置仍是 1986
gname, ga, gb = blocks_sorted[0]
lines[ga:ga] = alias

# 数据块插到 </head> 前
for i, l in enumerate(lines):
    if l.strip() == '</head>':
        head_at = i; break
json_block = ['<!-- ▼ 内容区（只改这里）：JSON 必须保持合法，改了不生效就是这里出问题 -->',
              '<script id="site-data" type="application/json">', blob, '</script>']
lines[head_at:head_at] = json_block

after_bytes = len('\n'.join(lines).encode('utf-8'))
print('---')
print('行数 %d -> %d' % (len(lines), len(lines)))
print('体积 %d -> %d B (%+d)' % (before_bytes, after_bytes, after_bytes - before_bytes))

if APPLY:
    io.open(P, 'wb').write('\n'.join(lines).encode('utf-8'))
    print('WRITTEN')
else:
    print('DRY RUN')
