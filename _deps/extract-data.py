# -*- coding: utf-8 -*-
"""抽取顶层常量表达式的原文，交 node 求值，判断是否纯字面量"""
import re, io, os, json, subprocess

P = r'C:\Users\35342\Doubao\chats\2026-11-10\new-chat\班级云库门户\index.html'
OUT = r'C:\Users\35342\Doubao\chats\2026-11-10\new-chat\班级云库门户\_deps\data'
if not os.path.isdir(OUT):
    os.makedirs(OUT)

NAMES = ['GATE_CODE','LAST_SYNC','KDOC','MEMBERS','SHARED','ROOT','OFFICERS','PORTALS',
         'RESOURCES','VPN_ENTRY','RES_ST','REPOS','TEMPLATES','NOTICES','NOTICE_STATE',
         'LEDGER_TPLS','ARCHIVE_DIRS','HANDOVER','AI_SERVICES','AI_GROUPS','AI_SITES']

s = io.open(P, 'rb').read().decode('utf-8')
lines = s.split('\n')

def expr_of(start_idx, eq_col):
    """从 start_idx 行 eq_col 之后开始，扫描到深度 0 的分号；返回原文与结束行"""
    buf = []
    i, col = start_idx, eq_col
    depth = 0
    in_s = None      # ' " `
    esc = False
    line_c = False   # 行注释
    blk_c = False    # 块注释
    while i < len(lines):
        line = lines[i]
        while col < len(line):
            ch = line[col]
            nxt = line[col + 1] if col + 1 < len(line) else ''
            if line_c:
                break
            if blk_c:
                if ch == '*' and nxt == '/':
                    blk_c = False; col += 1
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
        buf.append('\n')
        line_c = False
        i += 1; col = 0
    return ''.join(buf).strip(), i

CHK = os.path.join(OUT, '_eval.js')
io.open(CHK, 'wb').write(('const fs=require("fs");'
    'const t=fs.readFileSync(process.argv[2],"utf8");'
    'try{const v=new Function("return ("+t+"\\n)")();'
    'process.stdout.write(JSON.stringify(v===undefined?"__UNDEF__":v));}'
    'catch(e){process.stdout.write("__ERR__"+e.message);}').encode('utf-8'))

rows = []
for name in NAMES:
    hit = None
    for i, l in enumerate(lines):
        if re.match(r'^const\s+%s\s*=' % name, l):
            hit = i          # 取最后一次：跳过维护说明里的示例代码
    if hit is None:
        rows.append((name, 0, 0, 0, 'NOT FOUND')); continue
    eq = lines[hit].index('=')
    expr, endi = expr_of(hit, eq + 1)
    f = os.path.join(OUT, name + '.txt')
    io.open(f, 'wb').write(expr.encode('utf-8'))
    r = subprocess.run(['node', CHK, f], capture_output=True, text=True, encoding='utf-8', errors='replace')
    out = (r.stdout or '').strip()
    status = 'OK json' if out and not out.startswith('__') else ('ERR ' + out[:90] if out.startswith('__ERR__') else 'EMPTY')
    jsonf = os.path.join(OUT, name + '.json')
    if status == 'OK json':
        io.open(jsonf, 'wb').write(out.encode('utf-8'))
    rows.append((name, hit + 1, endi + 1, len(expr.encode('utf-8')), status))

print('%-16s %6s %6s %9s  %s' % ('name', 'start', 'end', 'bytes', 'status'))
tot = 0
for r in rows:
    print('%-16s %6d %6d %9d  %s' % r)
    tot += r[3]
print('---')
print('合计 %d B' % tot)
