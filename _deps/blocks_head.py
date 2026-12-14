# -*- coding: utf-8 -*-
"""打印每个 <script> 块的起行、字节、前若干行，用于重写依赖表 §2。"""
import re
import sys

P = r"C:\Users\35342\Doubao\chats\2026-11-10\new-chat\班级云库门户\index.html"
HEAD = int(sys.argv[1]) if len(sys.argv) > 1 else 7

s = open(P, encoding="utf-8").read()
idx = 0
for m in re.finditer(r"<script([^>]*)>", s):
    attrs = m.group(1).strip()
    line = s.count("\n", 0, m.start()) + 1
    end = s.find("</script", m.end())
    if end < 0:
        break
    body = s[m.end():end]
    nbytes = len(body.encode("utf-8"))
    nlines = body.count("\n") + 1
    print("=== blk%d  L%-6d %7d B  %5d 行  attrs=%s" % (idx, line, nbytes, nlines, attrs[:50]))
    for ln in body.split("\n")[:HEAD]:
        t = ln.strip()
        if t:
            print("      | " + t[:140])
    idx += 1
