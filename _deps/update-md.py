# -*- coding: utf-8 -*-
"""更新《依赖表.md》：标注整改已完成，补验收与新行号"""
import io, sys
P = r'C:\Users\35342\Doubao\chats\2026-11-10\new-chat\班级云库门户\依赖表.md'
s = io.open(P, 'rb').read().decode('utf-8')
orig = s

def rep(old, new, label):
    global s
    if old not in s:
        print('!! 未找到锚点:', label); return
    s = s.replace(old, new, 1)
    print('ok', label)

rep(
"> 静态扫描产出，未改动任何业务代码。文件：`index.html`（**404,277 B / 7,174 行**，远端 `main` 最新）。",
"> 静态扫描产出 + **2026-12-14 整改落地记录**。文件：`index.html`（**418,276 B / 8,070 行**）。\n"
"> 第 0–3 步已全部执行并通过验证，见 **§10**；下文 §3 / §8 保留为整改前的判断记录，标题已标「已改」。",
'头部')

rep(
"""| 项 | 值 |
|---|---|
| 总字节 / 行 | 404,277 B / 7,174 行 |
| `<style>` 单块 | 70,388 B（17.4%） |
| 内联 `<script>` | 8 块，合计 250,142 B（61.9%） |
| 外链 `<script>` | 2 个：`qrcode.min.js`、`jszip.min.js` |
| 视图 | **13** 个（main 4 + admin 9），比旧版多一个 `view-chat` |
| 存储键 | **33**：`cl_*` 30 + `cl-seat-no` 1 + `dafeiyu:*` 2 |
| 具名函数定义点 | 256 处（含约 18 处 `const x = (` 变量绑定被误收） |
| 同名组 | 9 组，其中**真同名函数 4 组**（paint / open / close / petHosts） |""",
"""| 项 | 值 |
|---|---|
| 总字节 / 行 | **418,276 B / 8,070 行**（整改前 405,235 / 6,810） |
| `<style>` 单块 | 70,388 B（16.8%） |
| 内容区 JSON 块 | 1 块，34,048 B（8.1%），L1103–2247 |
| 内联 JS `<script>` | **8 块，合计 263,119 B（62.9%）** |
| 外链 `<script>` | 2 个：`qrcode.min.js`、`jszip.min.js` |
| 视图 | **13** 个（main 4 + admin 9） |
| 存储键 | **33**，全部登记在 `KEYS`：外观 5 + 身份与偏好 21 + 数据 7；其中 `cl_ledger_token` 标记为 `never`（永不导出） |
| 具名函数定义点 | 266 处（含局部同名，非重复实现） |
| 同名组 | 8 组，其中**有意的转调 2 组**（`applyLook`、`petHosts`），**两份独立实现 0 组** |""",
'§1 底座')

rep('### 3.1 外观应用两套 —— 真问题，会白闪',
    '### 3.1 外观应用两套 —— 真问题，会白闪 —— ✅ 已改（§10.1 第 1a 条）', '§3.1')
rep('### 3.2 `petHosts` 两份 —— 真重复',
    '### 3.2 `petHosts` 两份 —— 真重复 —— ✅ 已改（§10.1 第 1b 条）', '§3.2')
rep('### 3.3 同名异物 —— 不是重复，但会让搜索指错',
    '### 3.3 同名异物 —— 不是重复，但会让搜索指错 —— ✅ 已改（§10.1 第 0 步）', '§3.3')
rep('### 3.4 存储访问 5 套封装 —— 键乱的结构原因',
    '### 3.4 存储访问 5 套封装 —— 键乱的结构原因 —— ✅ 已改（§10.1 第 1c/1d 条）', '§3.4')

rep('## 8. 按代价排的整改顺序',
    '## 8. 按代价排的整改顺序（2026-12-14：四步已全部执行，验收见 §10.2）', '§8 标题')
rep('### 第 0 步（半小时，零风险）：改名',
    '### 第 0 步（半小时，零风险）：改名 —— ✅ 已完成', '§8 第0步')
rep('### 第 1 步（一小时，低风险）：三条重复收敛',
    '### 第 1 步（一小时，低风险）：三条重复收敛 —— ✅ 已完成', '§8 第1步')
rep('### 第 2 步（半天，中风险）：内容与结构分离',
    '### 第 2 步（半天，中风险）：内容与结构分离 —— ✅ 已完成', '§8 第2步')
rep('### 第 3 步：全量出口（排除令牌）',
    '### 第 3 步：全量出口（排除令牌） —— ✅ 已完成', '§8 第3步')

TAIL = """

---

## 10. 整改落地（2026-12-14）

### 10.1 改了什么

| 步 | 动作 | 具体 |
|---|---|---|
| 0 | 四组同名函数改名 | `paint`→`paintSeatCard`（学号卡，L4476）/ `paintEnvBar`（环境条，L5718）；`open/close`→`openSettings`/`closeSettings`（设置框，L6796/6797）/ `openPlusMenu`/`closePlusMenu`（＋菜单，L7976/7975）。逻辑不动 |
| 1a | 外观套用收敛成一个入口 | blk0 新增 `window.__APPLY_LOOK(key,value)`（L1067）与 `window.__LOOK_FS`；开机从"五键各写一段"改成五次 `applyLook(...)`；blk7 的 `applyAccent / applyBg / applyDensity / applyRadius` 四个函数与字号点击全部转调它，`FS` 改为读 `window.__LOOK_FS`。**默认值与写变量的规则现在只有一份** |
| 1b | `petHosts` 合成一份 | blk8 导出 `window.__PET_HOSTS`（L7868）；blk7 的同名函数（L7365）保留壳、函数体改成转调。调用点一个没动 |
| 1c | 存储访问收敛到 `store` | `recall/save`（学号卡）、`remember/recalled`（环境条）改走 `store.get/set`；其余 14 处裸 `localStorage.*`（群聊昵称、桌宠形象与台词、AI 开关/偏好/强度）全部改 `store`。**现在全站只剩两处 `localStorage`**：blk0 的 `readKey`（开机早于 store，刻意独立）与 `store` 自身三行 |
| 1d | 键的边界写成一张表 | `const KEYS`（L3191）：`look` 5 / `id` 21 / `data` 7 / `never` 1。`keyList()` 是唯一键清单，导出与自检都读它 |
| 2 | 内容出结构 | 21 张表（名册 1.7 KB、模板 9.8 KB、42 条 AI 站点、通知、台账模板、归档目录、交接、分工…）共 **27,974 B 原表达式**搬进页头末尾的 `<script id="site-data" type="application/json">`（L1103–2247）。脚本侧只剩 `const DATA = JSON.parse(...)`（L3137）与 21 行 `const X = DATA.x` 别名（L3140–3164），引用点一个没改 |
| 3 | 全量出口 | 设置框新增「本机数据与备份」（按钮 L5911）：导出全部登记键、从备份恢复。**`cl_ledger_token` 永不导出**；恢复时旧备份里若带令牌也拒收；不认识的键不往存储里塞。`window.__BACKUP` 给控制台用，`keysUnregistered()` 做漏登记自检 |

体积变化：**405,235 → 418,276 B（+13,041 B，+3.2%）**，行数 6,810 → 8,070。其中 JSON 块 34 KB、`KEYS`+备份 5.7 KB、别名段 1 KB；删掉的原表达式 28 KB。增加的部分全是"内容与规则的集中"，不是新功能膨胀。

### 10.2 验收证据（headless Edge，2026-12-14）

| 项 | 结果 |
|---|---|
| 8 个 JS 块 `node --check` | 8/8 OK |
| 外观探针 `probe.html` | 17/17 PASS：`__APPLY_LOOK` 五键都生效、深色档 `--paper=#1A201D`、`dataset.theme=dark`、非法值兜底 `standard`、字号 `zoom=1.09` |
| 数据等价 `probe2.html`（新版 vs HEAD 版，双 iframe 同屏） | **21/21 逐字符相同**（`JSON.stringify` 全等）；视图 13 / 成员 45 / 资料 23 / 模板 6 / AI 站点 42 / 检索命中 3，两版一致；两侧无 error |
| 备份 `probe3.html` | 12/12 PASS：导出不含令牌、恢复能盖掉改乱的值、旧备份里的令牌被拒收、未知键被拒收、坏文件抛错、`keysUnregistered()` 返回 clean |
| 路由渲染 `probe4.html` | library / res / templates / notice / ledger / archive / chat / more 八个视图逐一切换，DOM 元素 21–255，无 error |
| 行为对照 | `#memberGrid` 在未过访问口令时为空，**HEAD 版同样为空**，属原有门禁行为，不是整改回归 |

### 10.3 整改后的位置（行号会漂，以脚本为准）

| 项 | 行 |
|---|---|
| 内容区 JSON 块 | 1103–2247 |
| `const DATA` / 别名段 | 3137 / 3140–3164 |
| `const store` | 3181 |
| `const KEYS` | 3191 |
| `backupDump` / `backupApply` / `keysUnregistered` | 3217 / 3236 / 3248 |
| `__APPLY_LOOK` 实现（blk0） | 1067 |
| `applyLook` 别名（设置框） | 6839 |
| `petHosts` 转调（设置框）/ `__PET_HOSTS` 实现（桌宠） | 7365 / 7868 |
| 设置框「本机数据与备份」按钮 | 5911 |

### 10.4 还没做的（有意留着）

- **物理拆文件、上框架、上构建**：没做，理由同 §8「不做」。
- **`MEMBERS` 等 21 张表的 schema 校验**：现在只保证 JSON 合法、字段照旧；没有加"缺字段就报警"的校验。加一层校验脚本约半小时，等你确认要不要。
- **外观两套逻辑的历史行号**：`_deps/keytrace.out.txt` 等扫描产物已按新文件重跑，文档里 §4 的逐键行号是**整改前**的，看当前位置查 `_deps/keytrace.out.txt`。

### 10.5 复跑

```
node --check 每个内联块      → python _deps/jscheck.py
外观 / 数据等价 / 备份 / 路由  → python -m http.server 8791 后开 _deps/probe{,2,3,4}.html
键与函数表                    → python _deps/scan_deps.py && python _deps/keytrace.py
```
"""
s = s.rstrip() + TAIL
io.open(P, 'wb').write(s.encode('utf-8'))
print('---')
print('依赖表 %d -> %d B' % (len(orig.encode('utf-8')), len(s.encode('utf-8'))))
