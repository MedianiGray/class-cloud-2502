# -*- coding: utf-8 -*-
"""统计每个内联 <script> 块的规模与函数/通道密度，供依赖表 §2 使用。"""
import re

P = r"C:\Users\35342\Doubao\chats\2026-11-10\new-chat\班级云库门户\index.html"
s = open(P, encoding="utf-8").read()
total = len(s.encode("utf-8"))

fn_decl = re.compile(r"(?<![.\w$])function\s+([A-Za-z_$][\w$]*)\s*\(")
fn_expr = re.compile(r"(?<![.\w$])(?:var|let|const)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?(?:function|\()")
chan = re.compile(r"window\.__[A-Za-z_$][\w$]*")

rows = []
for m in re.finditer(r"<script([^>]*)>", s):
    attrs = m.group(1)
    if "src=" in attrs:
        continue
    if "application/json" in attrs:
        kind = "json"
    else:
        kind = "js"
    line = s.count("\n", 0, m.start()) + 1
    end = s.find("</script", m.end())
    body = s[m.end():end]
    nb = len(body.encode("utf-8"))
    nl = body.count("\n") + 1
    iife = bool(re.match(r"\s*(/\*[\s\S]*?\*/\s*)?\(function", body))
    rows.append((line, kind, nb, nl, iife,
                 len(fn_decl.findall(body)), len(fn_expr.findall(body)),
                 len(chan.findall(body))))

print("total %d B  total lines %d" % (total, s.count("\n") + 1))
js_bytes = sum(r[2] for r in rows if r[1] == "js")
print("inline js bytes %d (%.1f%%)   json bytes %d (%.1f%%)" % (
    js_bytes, js_bytes * 100.0 / total,
    sum(r[2] for r in rows if r[1] == "json"),
    sum(r[2] for r in rows if r[1] == "json") * 100.0 / total))
print()
for i, r in enumerate(rows):
    print("L%-6d %-4s %7d B %5d 行  iife=%-5s fnDecl=%-3d fnExpr=%-3d chan=%-3d  share=%.1f%%" % (
        r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[2] * 100.0 / total))
