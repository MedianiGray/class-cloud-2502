#!/usr/bin/env node
/* 台账 HTTP 层测试（零依赖，真实 http + 内存 store）
 * node proxy/tcb-http/ledger.http.test.js */
"use strict";
const http = require("node:http");
const { createMemStore, createLedgerService, handleLedger } = require("./ledger");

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
  const store = createMemStore();
  const service = createLedgerService(store);
  const server = http.createServer((req, res) => {
    const url = new URL(req.url, "http://localhost");
    if (!/^\/(ledger|handover)/.test(url.pathname)) { res.writeHead(404); res.end(); return; }
    handleLedger({ req, res, url, readBody, sendJson, cors: {}, service, allowedOrigins: ALLOWED });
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
  // —— 无令牌：只读可用，写入默认拒绝 ——
  const locked = await startServer("");
  let r = await fetch(locked.base + "/ledger");
  check("无令牌 GET 只读 200", r.status === 200);
  r = await fetch(locked.base + "/ledger", { method: "POST", body: JSON.stringify({ item: "x" }) });
  check("无令牌 POST 被 403 拒绝", r.status === 403);
  r = await fetch(locked.base + "/handover");
  check("无令牌 GET handover 200", r.status === 200);
  // 白名单 Origin 免令牌放行；非白名单 Origin 无令牌仍拒绝
  r = await fetch(locked.base + "/ledger", {
    method: "POST", headers: { "origin": "https://medianigray.github.io" }, body: JSON.stringify({ item: "本站来源免令牌" })
  });
  check("本站 Origin 免令牌 POST 200", r.status === 200);
  r = await fetch(locked.base + "/ledger", {
    method: "POST", headers: { "origin": "http://evil.example.com" }, body: JSON.stringify({ item: "外部来源" })
  });
  check("外部 Origin 无令牌 403", r.status === 403);
  locked.close();

  // —— 配令牌：错令牌拒绝，正确令牌放行全链路 ——
  const open = await startServer("secret-123");
  r = await fetch(open.base + "/ledger", {
    method: "POST", headers: { "x-ledger-token": "wrong" }, body: JSON.stringify({ item: "x" })
  });
  check("错误令牌 403", r.status === 403);

  r = await fetch(open.base + "/ledger", {
    method: "POST", headers: { "x-ledger-token": "secret-123" }, body: JSON.stringify({ item: "第一条", no: "9" })
  });
  check("正确令牌 POST 新增 200", r.status === 200);
  const entry = (await r.json()).entry;

  r = await fetch(open.base + "/ledger", {
    method: "POST", headers: { "origin": "http://evil.example.com", "x-ledger-token": "secret-123" }, body: JSON.stringify({ item: "外部带令牌" })
  });
  check("外部 Origin 带正确令牌 200", r.status === 200);

  r = await fetch(open.base + `/ledger/${entry.id}/status`, {
    method: "POST", headers: { "x-ledger-token": "secret-123" }, body: JSON.stringify({ status: "done" })
  });
  check("POST status 改状态 200", r.status === 200 && (await r.json()).entry.status === "done");

  r = await fetch(open.base + "/handover", {
    method: "POST", headers: { "x-ledger-token": "secret-123" }, body: JSON.stringify({ map: { 1: true } })
  });
  check("POST handover 200", r.status === 200);
  r = await fetch(open.base + "/handover");
  check("handover 已落库", r.status === 200 && (await r.json()).handover[1] === true);

  r = await fetch(open.base + `/ledger/${entry.id}`, {
    method: "DELETE", headers: { "x-ledger-token": "secret-123" }
  });
  check("DELETE 删除 200", r.status === 200);

  r = await fetch(open.base + "/ledger", {
    method: "POST", headers: { "x-ledger-token": "secret-123" }, body: "not-json"
  });
  check("坏 JSON 回 400", r.status === 400);
  r = await fetch(open.base + "/nope");
  check("未知路由 404", r.status === 404);
  open.close();

  if (failures) { console.log(`\nHTTP 测试失败：${failures} 项`); process.exit(1); }
  console.log("\nHTTP 层测试全部通过。");
})().catch((e) => { console.error("测试异常：", e); process.exit(1); });
