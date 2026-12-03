#!/usr/bin/env node
/* 班级云库门户 · 静态健康检查（零依赖，Node 标准库）
 * 用法：node scripts/health-check.js
 * 检查：内联脚本编译 / 本地 JS 语法 / 资源引用 / 页内锚点 / 重复 id /
 *       调试残留 / 用户输入转义（XSS）/ 关键数据数组完整性。
 * 有真实错误时退出码 1，可直接挂 CI；JS 模板拼接、hash 路由等已知误报已过滤。 */
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { execSync } = require("node:child_process");

const ROOT = path.resolve(__dirname, "..");
const problems = [];
const note = (section, msg) => problems.push(`[${section}] ${msg}`);

/* ---- 收集 HTML / 本地 JS ---- */
const htmls = [];
const walk = (d, out, ext) => {
  for (const e of fs.readdirSync(d, { withFileTypes: true })) {
    const p = path.join(d, e.name);
    if (e.isDirectory()) { if (!/node_modules|\.git/.test(e.name)) walk(p, out, ext); }
    else if (!ext || e.name.endsWith(ext)) out.push(p);
  }
};
walk(ROOT, htmls, ".html");
const allFiles = [];
walk(ROOT, allFiles);
const fileSet = new Set(allFiles);

/* 1. 内联脚本编译 + 重复 id + 资源 + 锚点 */
const SKIP_JS = /tts-assets|\.min\.|dafeiyu\.iife|snt_|trellim|jszip/;
for (const h of htmls) {
  const html = fs.readFileSync(h, "utf8");
  const rel = path.relative(ROOT, h);

  for (const m of html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)) {
    const attrs = m[1] || "";
    if (/\bsrc=/.test(attrs)) continue;
    if (/type\s*=\s*["'](?:module|importmap|application\/json)/i.test(attrs)) continue;
    try { new vm.Script(m[2]); } catch (e) { note("内联JS", `${rel}: ${e.message}`); }
  }

  const ids = [];
  for (const m of html.matchAll(/\bid="([^"]+)"/g)) ids.push(m[1]);
  const dup = ids.filter((x, i) => ids.indexOf(x) !== i);
  if (dup.length) note("重复id", `${rel}: ${[...new Set(dup)].join(", ")}`);

  for (const m of html.matchAll(/(?:href|src)\s*=\s*"([^"]+)"/g)) {
    let u = m[1];
    if (/^(https?:|data:|mailto:|tel:|about:|#)/.test(u)) continue;
    if (/('\s*\+|\+\s*'|\$\{)/.test(u)) continue; // JS 模板拼接，非静态资源
    const target = u.split("#")[0];
    if (!target) continue;
    const fp = path.normalize(path.join(path.dirname(h), target));
    const isDirRef = target === "./" || target.endsWith("/");
    const ok = isDirRef ? fs.existsSync(fp) && fs.statSync(fp).isDirectory() : fileSet.has(fp);
    if (!ok) note("缺失资源", `${rel}: ${u}`);
  }

  const pageIds = new Set(ids);
  for (const m of html.matchAll(/href\s*=\s*"#([^"]+)"/g)) {
    const a = m[1];
    if (a.startsWith("/")) continue; // hash 路由（#/main 等），非 DOM 锚点
    if (!pageIds.has(a)) note("断锚点", `${rel}: #${a}`);
  }
}

/* 2. 本地 JS 语法检查（跳过第三方库 / 打包产物） */
for (const f of allFiles) {
  if (!f.endsWith(".js") || SKIP_JS.test(f)) continue;
  try { execSync(`node --check "${f}"`, { stdio: "pipe" }); }
  catch (e) { note("本地JS", `${path.relative(ROOT, f)}: ${(e.stderr || e.message).toString().split("\n")[0]}`); }
}

/* 3. 调试残留：服务端启动日志（lan-chat/server.js）允许 console，其余自写代码不允许 */
const ALLOW_CONSOLE = [
  path.join(ROOT, "tools/lan-chat/server.js"),
  path.join(ROOT, "tools/lan-chat/smoke-test.js"),
  path.join(ROOT, "proxy/tcb-http/index.js")
];
const DEBUG_RE = /console\.log|debugger|TODO|FIXME/;
for (const f of allFiles) {
  if (!/\.(html|js)$/.test(f) || SKIP_JS.test(f)) continue;
  if (f.startsWith(path.join(ROOT, "scripts") + path.sep)) continue; // 检查工具自身豁免
  if (/proxy[\\/](tcb|cloudbase-wps|deno|netlify)([\\/]|$)/.test(f)) continue; // 历史试错留档（tcb-http 不排除）
  if (/[\\/]\.archive[\\/]/.test(f)) continue; // 归档旧版快照，不参与现役门禁
  const isTestFile = /\.test\.js$/.test(f);
  const lines = fs.readFileSync(f, "utf8").split("\n");
  lines.forEach((line, i) => {
    if (!DEBUG_RE.test(line)) return;
    const onlyConsole = /console\.log/.test(line) && !/debugger|TODO|FIXME/.test(line);
    if (onlyConsole && (ALLOW_CONSOLE.includes(f) || isTestFile)) return;
    note("调试残留", `${path.relative(ROOT, f)}:${i + 1} ${line.trim().slice(0, 80)}`);
  });
}

/* 4. 用户输入转义（XSS 收口） */
const indexSrc = fs.readFileSync(path.join(ROOT, "index.html"), "utf8");
if (!/function escHtml\s*\(/.test(indexSrc)) note("XSS", "主站缺少统一 escHtml 转义函数");
for (const field of ["it.item", "it.note"]) {
  const re = new RegExp(`escHtml\\(${field.replace(/[.]/g, "\\.")}\\)`);
  if (!re.test(indexSrc)) note("XSS", `台账渲染未对 ${field} 转义`);
}
const chatHtml = fs.readFileSync(path.join(ROOT, "tools/lan-chat/public/index.html"), "utf8");
if (!/body\.textContent\s*=\s*m\.text/.test(chatHtml)) note("XSS", "聊天室消息未走 textContent");

/* 5. 关键数据数组完整性 */
function extractArray(name) {
  const m = indexSrc.match(new RegExp(`const ${name} = \\[([\\s\\S]*?)\\];`));
  if (!m) throw new Error(`未找到数组 ${name}`);
  return eval("[" + m[1] + "]");
}
const expect = [
  ["AI_SITES", 42, ["n", "u", "d", "g"]],
  ["RESOURCES", 23, ["t", "h", "c"]],
  ["AI_SERVICES", 8, ["n", "u", "d"]]
];
for (const [name, count, fields] of expect) {
  let arr;
  try { arr = extractArray(name); } catch (e) { note("数据完整", e.message); continue; }
  if (arr.length !== count) note("数据完整", `${name} 条数 ${arr.length} ≠ ${count}`);
  arr.forEach((x, i) => {
    const miss = fields.filter(f => x[f] === undefined || x[f] === "");
    if (miss.length) note("数据完整", `${name}[${i}] 缺字段 ${miss.join(",")}`);
  });
}

/* ---- 汇总 ---- */
console.log(`扫描 HTML ${htmls.length} 个；根目录 ${path.relative(ROOT, ROOT) || "."}`);
if (problems.length) {
  console.log(problems.join("\n"));
  console.log(`\n健康检查未通过：${problems.length} 个问题。`);
  process.exit(1);
}
console.log("✓ 健康检查全部通过：编译/语法/资源/锚点/重复id/调试残留/XSS转义/数据完整性。");
