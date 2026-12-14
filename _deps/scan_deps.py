# -*- coding: utf-8 -*-
"""静态扫描：班级云库门户单文件的依赖事实（函数重复 / 存储键 / 视图 / 脚本块）"""
import re, json, bisect, os

P = r'C:\Users\35342\Doubao\chats\2026-11-10\new-chat\班级云库门户\index.html'
OUT = os.path.dirname(os.path.abspath(__file__))
raw = open(P, 'rb').read()
text = raw.decode('utf-8')
lines = text.split('\n')

starts = [0]
for m in re.finditer('\n', text):
    starts.append(m.end())

def line_of(pos):
    return bisect.bisect_right(starts, pos)

def mask(s):
    """把字符串与注释替换为空格，保留换行与结构；模板串整体遮蔽"""
    out = list(s)
    i, n = 0, len(s)
    st = 0  # 0 code 1 line 2 block 3 sq 4 dq 5 tpl
    while i < n:
        c = s[i]
        if st == 0:
            if c == '/' and i + 1 < n and s[i+1] == '/':
                st = 1; out[i] = ' '; out[i+1] = ' '; i += 2; continue
            if c == '/' and i + 1 < n and s[i+1] == '*':
                st = 2; out[i] = ' '; out[i+1] = ' '; i += 2; continue
            if c == "'":
                st = 3; out[i] = ' '; i += 1; continue
            if c == '"':
                st = 4; out[i] = ' '; i += 1; continue
            if c == '`':
                st = 5; out[i] = ' '; i += 1; continue
            i += 1; continue
        if st == 1:
            if c == '\n':
                st = 0; i += 1; continue
            out[i] = ' '; i += 1; continue
        if st == 2:
            if c == '*' and i + 1 < n and s[i+1] == '/':
                out[i] = ' '; out[i+1] = ' '; st = 0; i += 2; continue
            if c != '\n': out[i] = ' '
            i += 1; continue
        if st == 3:
            if c == '\\':
                out[i] = ' '
                if i+1 < n and s[i+1] != '\n': out[i+1] = ' '
                i += 2; continue
            if c == "'":
                out[i] = ' '; st = 0; i += 1; continue
            if c != '\n': out[i] = ' '
            i += 1; continue
        if st == 4:
            if c == '\\':
                out[i] = ' '
                if i+1 < n and s[i+1] != '\n': out[i+1] = ' '
                i += 2; continue
            if c == '"':
                out[i] = ' '; st = 0; i += 1; continue
            if c != '\n': out[i] = ' '
            i += 1; continue
        if st == 5:
            if c == '\\':
                out[i] = ' '
                if i+1 < n and s[i+1] != '\n': out[i+1] = ' '
                i += 2; continue
            if c == '`':
                out[i] = ' '; st = 0; i += 1; continue
            if c != '\n': out[i] = ' '
            i += 1; continue
    return ''.join(out)

# ---------- 块 ----------
blocks = []
for m in re.finditer(r'<script([^>]*)>', text):
    tag = m.group(0)
    if 'src=' in tag:
        blocks.append({'kind': 'external', 'tag': tag, 'start': m.end(), 'end': m.end()})
        continue
    e = text.find('</script>', m.end())
    if e < 0: e = len(text)
    blocks.append({'kind': 'inline', 'tag': tag, 'start': m.end(), 'end': e})

style_start = text.find('<style')
style_end = text.find('</style>')
style_bytes = len(text[style_start:style_end].encode('utf-8')) if style_start >= 0 else 0
script_bytes = sum(len(text[b['start']:b['end']].encode('utf-8')) for b in blocks)

# ---------- 函数 ----------
FUNC = re.compile(r'(?:^|[\s;{}()])(?:async\s+)?function\s*\*?\s*([A-Za-z_$][\w$]*)?\s*\(')
ASSIGN = re.compile(r'(?:var|let|const)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?(?:function\b|\()')

def body_end(m, i):
    j = m.find('{', i)
    if j < 0: return None
    d = 0
    while j < len(m):
        c = m[j]
        if c == '{': d += 1
        elif c == '}':
            d -= 1
            if d == 0: return j
        j += 1
    return None

funcs = []
for bi, b in enumerate(blocks):
    if b['kind'] != 'inline': continue
    body = text[b['start']:b['end']]
    msk = mask(body)
    seen = set()
    for pat in (FUNC, ASSIGN):
        for m in pat.finditer(msk):
            name = m.group(1)
            if not name: continue
            if pat is FUNC and name in ('if','for','while','switch','catch','return','typeof','function'):
                continue
            e = body_end(msk, m.end())
            if e is None: continue
            key = (name, m.start())
            if key in seen: continue
            seen.add(key)
            gs = b['start'] + m.start()
            ge = b['start'] + e
            funcs.append({
                'name': name,
                'script': bi,
                'startLine': line_of(gs),
                'endLine': line_of(ge),
                'chars': ge - gs,
                'bodyStart': gs,
                'bodyEnd': ge,
            })

# 去重（同名同起点的重复命中）
uniq = {}
for f in funcs:
    uniq[(f['name'], f['startLine'])] = f
funcs = sorted(uniq.values(), key=lambda x: x['bodyStart'])

# 调用计数（masked 全文）
full_msk = mask(text)
calls = {}
for f in funcs:
    n = f['name']
    c = len(re.findall(r'(?<![\w$.])' + re.escape(n) + r'\s*\(', full_msk))
    # 减去定义本身
    calls[n] = c

dup = {}
for f in funcs:
    dup.setdefault(f['name'], []).append(f)
dup = {k: v for k, v in dup.items() if len(v) > 1}

# ---------- 键 ----------
keys = {}
KEYMAP = {}
for m in re.finditer(r'(?:var|let|const)\s+([A-Z][A-Z0-9_]{2,})\s*=\s*[\'"](cl_[a-z0-9_]+)[\'"]', text):
    KEYMAP[m.group(1)] = m.group(2)

KREF = re.compile(r'([\'"])(cl_[a-z0-9_]+)\1')
for m in KREF.finditer(text):
    k = m.group(2)
    pos = m.start()
    ln = line_of(pos)
    before = text[max(0, pos-90):pos]
    before_m = full_msk[max(0, pos-90):pos]
    op = 'ref'
    if re.search(r'(getItem|\.get)\s*\(\s*$', before_m) or re.search(r'(getItem|\.get)\s*\(\s*$', before):
        op = 'read'
    elif re.search(r'(setItem|\.set)\s*\(\s*$', before_m) or re.search(r'(setItem|\.set)\s*\(\s*$', before):
        op = 'write'
    elif re.search(r'(removeItem|\.del)\s*\(\s*$', before_m) or re.search(r'(removeItem|\.del)\s*\(\s*$', before):
        op = 'del'
    keys.setdefault(k, {'read': [], 'write': [], 'del': [], 'ref': []})[op].append(ln)

# 变量形式的键：localStorage.xxx(KEY)
VARREF = re.compile(r'localStorage\.(getItem|setItem|removeItem)\s*\(\s*([A-Z][A-Z0-9_]{2,})\s*\)')
for m in VARREF.finditer(text):
    v = m.group(2)
    k = KEYMAP.get(v)
    if not k: continue
    ln = line_of(m.start())
    op = {'getItem': 'read', 'setItem': 'write', 'removeItem': 'del'}[m.group(1)]
    keys.setdefault(k, {'read': [], 'write': [], 'del': [], 'ref': []})[op].append(ln)

# ---------- 视图 ----------
views = []
for m in re.finditer(r'<(?:section|main|article|div)[^>]*\bid="([a-zA-Z][\w-]*)"[^>]*>', text):
    vid = m.group(1)
    views.append({'id': vid, 'line': line_of(m.start())})
vseen = {}
for v in views:
    vseen.setdefault(v['id'], v)
views = list(vseen.values())

# 视图相关引用（每次出现 id 字符串）
for v in views:
    occ = [line_of(m.start()) for m in re.finditer(r'[\'"]' + re.escape(v['id']) + r'[\'"]', text)]
    v['jsRefs'] = occ

# ---------- 输出 ----------
data = {
    'file': P,
    'bytes': len(raw),
    'lines': len(lines),
    'styleBytes': style_bytes,
    'scriptBytes': script_bytes,
    'blocks': [{'i': i, 'kind': b['kind'], 'startLine': line_of(b['start']), 'endLine': line_of(b['end']),
                'bytes': len(text[b['start']:b['end']].encode('utf-8')),
                'iife': bool(re.match(r'\s*\(\s*(?:async\s*)?function|^\s*\(\s*\(\s*\)\s*=>|\s*\(\s*\(\s*\)\s*=>',
                                      text[b['start']:b['start']+200]))} for i, b in enumerate(blocks)],
    'funcCount': len(funcs),
    'dupFuncs': {k: [{'line': f['startLine'], 'endLine': f['endLine'], 'script': f['script'], 'chars': f['chars']} for f in v]
                 for k, v in sorted(dup.items(), key=lambda x: -len(x[1]))},
    'keys': {k: v for k, v in sorted(keys.items())},
    'views': views,
    'funcs': [{'name': f['name'], 'line': f['startLine'], 'endLine': f['endLine'], 'script': f['script'], 'chars': f['chars']}
              for f in funcs],
}
open(os.path.join(OUT, 'deps.json'), 'w', encoding='utf-8').write(json.dumps(data, ensure_ascii=False, indent=1))

print('bytes', data['bytes'], 'lines', data['lines'])
print('styleBytes', style_bytes, 'scriptBytes', script_bytes)
print('blocks', len(blocks), 'inline', sum(1 for b in blocks if b['kind']=='inline'))
print('funcs', len(funcs), 'dupgroups', len(dup))
for k, v in sorted(dup.items(), key=lambda x: -len(x[1])):
    if len(v) > 1:
        print('  DUP', k, len(v), [f['startLine'] for f in v])
print('keys', len(keys))
print('views', len(views), [v['id'] for v in views][:20])
