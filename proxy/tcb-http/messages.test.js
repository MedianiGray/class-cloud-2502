#!/usr/bin/env node
/* 门户群聊 业务 + HTTP 测试（零依赖，真实 http + 内存 store）
 * node proxy/tcb-http/messages.test.js */
"use strict";
const http = require("node:http");
const { createMemStore } = require("./ledger");
const { createMessageService, handleMessages } = require("./messages");

const ALLOWED = ["https://medianigray.github.io", "http://127.0.0.1:8766", "http://localhost:8766"];

function readBody(req) {
  return new Promise((resolve, reject) => {
    let b = "";
    req.on("data", (c) => { b += c; if (b.length > 20000) { reject(new Error("big")); req.destroy(); } });
    req.on("end", () => resolve(b));
    req.on("error", reject);
  });
}
function sendJson(res, status, obj, cors) {
  res.writeHead(status, Object.assign({ "content-type": "application/json", "cache-control": "no-store" }, cors || {}));
  res.end(JSON.stringify(obj));
}
function startServer(token) {
  process.env.LEDGER_TOKEN = token || "";
  const service = createMessageService(createMemStore());
  const server = http.createServer((req, res) => {
    const url = new URL(req.url, "http://localhost");
    if (url.pathname.indexOf("/messages") !== 0) { res.writeHead(404); res.end(); return; }
    handleMessages({ req, res, url, readBody, sendJson, cors: {}, service, allowedOrigins: ALLOWED });
  });
  return new Promise((resolve) => server.listen(0, "127.0.0.1", () => {
    resolve({ base: "http://127.0.0.1:" + server.address().port, close: () => server.close() });
  }));
}

let failures = 0;
function check(name, cond, extra) {
  if (cond) console.log("  ✓ " + name);
  else { failures++; console.log("  ✗ " + name + (extra ? " — " + extra : "")); }
}

(async () => {
  // —— 业务层 ——
  const svc = createMessageService(createMemStore());
  const m1 = await svc.add({ name: "祖悦", content: "第一条" });
  check("新增生成 id/at", !!m1.id && typeof m1.at === "number" && m1.name === "祖悦");
  const m2 = await svc.add({ name: "", content: "匿名默认昵称" });
  check("昵称留空回落同学", m2.name === "同学");
  let threw = false;
  try { await svc.add({ content: "   " }); } catch (e) { threw = e.statusCode === 400; }
  check("空内容报 400", threw);
  const long = await svc.add({ name: "x".repeat(40), content: "y".repeat(500) });
  check("字段截断", long.name.length === 20 && long.content.length === 400);
  const inc = await svc.list(m1.id);
  check("since 只回增量", inc.length === 2 && inc.every((m) => Number(m.id) > Number(m1.id)));
  const all = await svc.list();
  check("无 since 拉全部", all.length === 3);

  // —— 最小防刷限频（独立实例，避免污染上面的缓存）——
  const rate = createMessageService(createMemStore());
  await rate.add({ name: "测限", content: "第一条" });
  let burst = false;
  try { await rate.add({ name: "测限", content: "第二条" }); } catch (e) { burst = e.statusCode === 429; }
  check("自定义昵称连发间隔内 429", burst);
  await rate.add({ name: "另一个", content: "同一句话" });
  let dup = false;
  try { await rate.add({ name: "另一个", content: "同一句话" }); } catch (e) { dup = e.statusCode === 429; }
  check("相同内容短时重复 429", dup);
  const anon = createMessageService(createMemStore());
  await anon.add({ name: "", content: "匿名甲" });
  let anonOk = true;
  try { await anon.add({ name: "", content: "匿名乙" }); } catch (e) { anonOk = false; }
  check("匿名昵称不按间隔限频", anonOk);

  // —— HTTP 鉴权 ——
  const srv = await startServer("");
  let r = await fetch(srv.base + "/messages");
  check("GET 只读 200", r.status === 200);
  r = await fetch(srv.base + "/messages", { method: "POST", body: JSON.stringify({ content: "x" }) });
  check("无令牌 POST 403", r.status === 403);
  r = await fetch(srv.base + "/messages", {
    method: "POST", headers: { "origin": "https://medianigray.github.io" }, body: JSON.stringify({ name: "a", content: "本站免令牌" })
  });
  check("本站 Origin 免令牌 200", r.status === 200 && (await r.json()).message.content === "本站免令牌");
  r = await fetch(srv.base + "/messages", {
    method: "POST", headers: { "origin": "https://evil.example.com" }, body: JSON.stringify({ content: "外部" })
  });
  check("外部 Origin 无令牌 403", r.status === 403);
  srv.close();

  const open = await startServer("secret-123");
  r = await fetch(open.base + "/messages", {
    method: "POST", headers: { "origin": "https://evil.example.com", "x-ledger-token": "secret-123" },
    body: JSON.stringify({ name: "b", content: "外部带令牌" })
  });
  check("外部带令牌 200", r.status === 200);
  r = await fetch(open.base + "/messages", {
    method: "POST", headers: { "x-ledger-token": "secret-123" }, body: "not-json"
  });
  check("坏 JSON 400", r.status === 400);
  const posted = await (await fetch(open.base + "/messages", {
    method: "POST", headers: { "x-ledger-token": "secret-123" }, body: JSON.stringify({ content: "待删" })
  })).json();
  r = await fetch(open.base + "/messages/" + posted.message.id, {
    method: "DELETE", headers: { "x-ledger-token": "secret-123" }
  });
  check("DELETE 消息 200", r.status === 200);
  r = await fetch(open.base + "/messages/" + posted.message.id, {
    method: "DELETE", headers: { "x-ledger-token": "secret-123" }
  });
  check("再删 404", r.status === 404);
  r = await fetch(open.base + "/messages", { method: "PUT" });
  check("其他方法 405", r.status === 405);
  open.close();

  if (failures) { console.log(`\n消息测试失败：${failures} 项`); process.exit(1); }
  console.log("\n消息模块测试全部通过。");
})().catch((e) => { console.error("测试异常：", e); process.exit(1); });
