# -*- coding: utf-8 -*-
"""第 0+1 步：同名改名 / petHosts 合并 / 外观套用收敛 / 存储封装收敛
用法: python patch-step01.py        试运行，只打印命中
      python patch-step01.py apply  写回文件
"""
import re, sys, io

P = r'C:\Users\35342\Doubao\chats\2026-11-10\new-chat\班级云库门户\index.html'
APPLY = len(sys.argv) > 1 and sys.argv[1] == 'apply'
src = io.open(P, 'rb').read().decode('utf-8')
lines = src.split('\n')
OLD_LEN = len(lines)

report = []
def sub_range(a, b, pattern, repl, label, expect=None):
    n = 0
    rx = re.compile(pattern)
    for i in range(a - 1, min(b, len(lines))):
        new = rx.sub(repl, lines[i])
        if new != lines[i]:
            cnt = len(rx.findall(lines[i]))
            lines[i] = new
            n += cnt
    flag = '' if expect is None or n == expect else '  <<< 期望 %s' % expect
    report.append('%-46s %2d%s' % (label, n, flag))
    return n

def replace_line(a, old, new, label):
    n = 0
    for i in range(a - 1, min(a, len(lines))):
        if old in lines[i]:
            lines[i] = lines[i].replace(old, new); n += 1
    report.append('%-46s %2d' % (label, n))
    return n

def insert_after(a, text, label):
    lines.insert(a, text)
    report.append('%-46s  +1 @L%d' % (label, a))

# ---------- blk9 L7068-7169：＋菜单 open/close 改名 ----------
sub_range(7068, 7169, r'(?<![.\w$])close\(', 'closePlusMenu(', 'blk9 close->closePlusMenu')
sub_range(7068, 7169, r'(?<![.\w$])open\(',  'openPlusMenu(',  'blk9 open->openPlusMenu')

# ---------- blk7 L5897-6533：设置框 open/close 改名 ----------
sub_range(5897, 6533, r'(?<![.\w$])open\(',  'openSettings(',  'blk7 open->openSettings', 1)
sub_range(5897, 6533, r'(?<![.\w$])close\(', 'closeSettings(', 'blk7 close->closeSettings', 1)
sub_range(5897, 6533, r', close\)', ', closeSettings)', 'blk7 close as callback', 2)
sub_range(5897, 6533, r'= open;', '= openSettings;', 'blk7 __SETTINGS_OPEN 指向', 1)

# ---------- 以下为插入：必须按行号降序，否则先插的行会顶飞后面的行号 ----------
insert_after(6972, '  window.__PET_HOSTS = petHosts;   /* 唯一实现：设置框与对话面板都调这里 */', 'blk8 导出 __PET_HOSTS')
insert_after(6471, '    if (window.__PET_HOSTS) return window.__PET_HOSTS();', 'blk7 petHosts 转调')
insert_after(6013, '    if (window.__APPLY_LOOK) return window.__APPLY_LOOK("cl_bg", v);', 'blk7 applyBg 转调')
insert_after(5991, '    if (window.__APPLY_LOOK) return window.__APPLY_LOOK("cl_radius", v);', 'blk7 applyRadius 转调')
insert_after(5969, '    if (window.__APPLY_LOOK) return window.__APPLY_LOOK("cl_density", v);', 'blk7 applyDensity 转调')
insert_after(5949, '  function applyLook(k, v){ if (window.__APPLY_LOOK) window.__APPLY_LOOK(k, v); }', 'blk7 applyLook 别名')
insert_after(5916, '    if (window.__APPLY_LOOK) return window.__APPLY_LOOK("cl_accent", v);', 'blk7 applyAccent 转调')

# ---------- blk7：FS 单源 + 字号走 applyLook ----------
sub_range(5897, 6533, r'var FS = \{ small:"0\.92", normal:"1", large:"1\.09" \};',
          'var FS = window.__LOOK_FS || { small:"0.92", normal:"1", large:"1.09" };', 'blk7 FS 引用 __LOOK_FS', 1)
sub_range(5897, 6533, r'document\.documentElement\.style\.zoom = FS\[b\.dataset\.fs\] \|\| "1";',
          'applyLook("cl_font_scale", b.dataset.fs);', 'blk7 字号点击走 applyLook', 1)
insert_after(5949, '  function applyLook(k, v){ if (window.__APPLY_LOOK) window.__APPLY_LOOK(k, v); }', 'blk7 applyLook 别名')

# ---------- blk7：petHosts 转调唯一实现 ----------
insert_after(6471, '    if (window.__PET_HOSTS) return window.__PET_HOSTS();', 'blk7 petHosts 转调')

# ---------- blk8：导出唯一实现 ----------
insert_after(6972, '  window.__PET_HOSTS = petHosts;   /* 唯一实现：设置框与对话面板都调这里 */', 'blk8 导出 __PET_HOSTS')

# ---------- blk5 L4800-4887：存储走 store，paint 改名 ----------
replace_line(4818, 'try { localStorage.setItem(KEY, v); } catch (e) {}', 'try { store.set(KEY, v); } catch (e) {}', 'blk5 remember -> store.set')
replace_line(4819, 'try { return localStorage.getItem(KEY); } catch (e) { return null; }', 'try { return store.get(KEY); } catch (e) { return null; }', 'blk5 recalled -> store.get')
sub_range(4800, 4887, r'(?<![.\w$])paint\(', 'paintEnvBar(', 'blk5 paint->paintEnvBar(调)')
sub_range(4800, 4887, r'= paint;', '= paintEnvBar;', 'blk5 __paintEnv 指向')
sub_range(4800, 4887, r'setTimeout\(paint, 1200\)', 'setTimeout(paintEnvBar, 1200)', 'blk5 setTimeout 指向')

# ---------- blk3 L3556-3608：存储走 store，paint 改名 ----------
replace_line(3566, 'try { return localStorage.getItem(KEY) || ""; } catch(e){ return ""; }', 'try { return store.get(KEY) || ""; } catch(e){ return ""; }', 'blk3 recall -> store.get')
replace_line(3567, 'try { localStorage.setItem(KEY, no); } catch(e){}', 'try { store.set(KEY, no); } catch(e){}', 'blk3 save -> store.set')
sub_range(3556, 3608, r'(?<![.\w$])paint\(', 'paintSeatCard(', 'blk3 paint->paintSeatCard')

# ---------- blk0 L1010-1090：外观套用收敛 ----------
# 删掉两段直读应用，块末换成 applyLook 定义 + 开机调用
NEW_TAIL = [
'  /* 字号 / 密度 / 圆角 / 底色 / 强调色：统一走 applyLook，设置面板也调它 */',
'  var FS = { small:"0.92", normal:"1", large:"1.09" };',
'  window.__LOOK_FS = FS;',
'  function readKey(k){ try { return localStorage.getItem(k); } catch(e){ return null; } }',
'  function applyLook(key, value){',
'    var r = document.documentElement.style;',
'    if (key === "cl_accent") {',
'      var ac = resolve(value);',
'      r.setProperty("--green", ac.base);',
'      r.setProperty("--green2", ac.light);',
'      r.setProperty("--green-d", ac.dark);',
'      return;',
'    }',
'    if (key === "cl_bg") {',
'      var bg = resolveBgReal(value);',
'      r.setProperty("--paper", bg.paper);',
'      r.setProperty("--paper2", bg.paper2);',
'      r.setProperty("--card", bg.card);',
'      r.setProperty("--line", bg.line);',
'      r.setProperty("--line2", bg.line2);',
'      r.setProperty("--ink", bg.ink);',
'      r.setProperty("--ink2", bg.ink2);',
'      r.setProperty("--ink3", bg.ink3);',
'      document.documentElement.dataset.theme = bg.id === "dark" ? "dark" : "light";',
'      return;',
'    }',
'    if (key === "cl_font_scale") { r.zoom = FS[value] || "1"; return; }',
'    if (key === "cl_density") { document.documentElement.dataset.density = value === "compact" ? "compact" : "comfort"; return; }',
'    if (key === "cl_radius") { document.documentElement.dataset.radius = (value === "sharp" || value === "round") ? value : "standard"; return; }',
'  }',
'  window.__APPLY_LOOK = applyLook;',
'  /* 开机先套一遍，避免刷新闪一下默认色 */',
'  applyLook("cl_accent", readKey("cl_accent"));',
'  applyLook("cl_bg", readKey("cl_bg"));',
'  applyLook("cl_font_scale", readKey("cl_font_scale"));',
'  applyLook("cl_density", readKey("cl_density"));',
'  applyLook("cl_radius", readKey("cl_radius"));',
]
# 当前 blk0 结构（按文本锚点，不靠行号）
assert lines[1036].strip().startswith('var saved = null;'), lines[1036]
assert lines[1067].strip().startswith('var bgSaved = null;'), lines[1067]
assert lines[1078].strip().startswith('/* 字号档位'), lines[1078]
del lines[1067:1088]      # 1068-1088：底色应用 + 字号/密度/圆角直读
# 强调色应用 6 行 -> 1 行（锚点定位，不用行号）
for i in range(1009, 1100):
    if lines[i].strip().startswith('var saved = null;'):
        j = i
        while 'document.documentElement.style' not in lines[j]:
            j += 1
        end = j
        while '"--green-d"' not in lines[end]:
            end += 1
        lines[i:end + 1] = ['  /* 强调色 / 底色 / 字号 / 密度 / 圆角的实际写入见块末 applyLook */']
        break
# applyLook 定义 + 开机套用，插在 IIFE 结束行 })(); 之前
for i in range(1009, 1105):
    if lines[i].strip() == '})();':
        lines[i:i] = NEW_TAIL
        break
report.append('%-46s  blk0 收敛（%d -> %d 行）' % ('blk0 applyLook 收敛', OLD_LEN, len(lines)))

print('\n'.join(report))
print('---')
print('lines', OLD_LEN, '->', len(lines))
print('--- blk0 结果片段 ---')
for i in range(1050, 1102):
    print('%d\t%s' % (i + 1, lines[i]))
if APPLY:
    io.open(P, 'wb').write('\n'.join(lines).encode('utf-8'))
    print('WRITTEN')
else:
    print('DRY RUN')
