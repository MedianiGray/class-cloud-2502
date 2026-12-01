#!/usr/bin/env node
/* 局域网聊天室中继 · 烟雾测试（零依赖）
 * 用法：node tools/lan-chat/smoke-test.js
 * 自动拉起 server.js（随机端口），跑完即关并清理 data.json，不污染仓库。
 * 任一断言失败则退出码 1。 */
"use strict";
const http = require("node:http");
const { spawn } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");

const PORT = 8799;
const BASE = { host: "127.0.0.1", port: PORT };
const DATA = path.join(__dirname, "data.json");
let failures = 0;

function req(method, p, body, headers = {}) {
  return new Promise((resolve, reject) => {
    const r = http.request({ ...BASE, method, path: p, headers }, (res) => {
      const chunks = [];
      res.on("data", (c) => chunks.push(c));
      res.on("end", () => {
        const raw = Buffer.concat(chunks).toString("utf8");
        let json = null;
        try { json = raw ? JSON.parse(raw) : null; } catch {}
        resolve({ status: res.statusCode, json, raw, headers: res.headers });
      });
    });
    r.on("error", reject);
    if (body) r.end(body); else r.end();
  });
}

function check(name, cond, extra) {
  if (cond) { console.log(`  ✓ ${name}`); }
  else { failures++; console.log(`  ✗ ${name}${extra ? " — " + extra : ""}`); }
}

function waitReady(tries = 40) {
  return new Promise((resolve, reject) => {
    const tick = () => req("GET", "/api/messages").then(resolve).catch(() => {
      if (--tries <= 0) reject(new Error("server 未就绪")); else setTimeout(tick, 100);
    });
    tick();
  });
}

(async () => {
  const child = spawn(process.execPath, [path.join(__dirname, "server.js")], {
    env: { ...process.env, PORT: String(PORT) },
    stdio: "ignore"
  });
  try {
    await waitReady();

    console.log("静态与路由：");
    const home = await req("GET", "/");
    check("首页 200 且为 HTML", home.status === 200 && /text\/html/.test(home.headers["content-type"]));
    const miss = await req("GET", "/nope.html");
    check("缺失静态文件 404", miss.status === 404);
    const noApi = await req("GET", "/api/nope");
    check("未知接口 404", noApi.status === 404);
    const put = await req("PUT", "/");
    check("静态非 GET 方法 405", put.status === 405);

    console.log("消息收发：");
    const ok = await req("POST", "/api/messages", JSON.stringify({ name: "阿祖", text: "你好" }),
      { "content-type": "application/json" });
    check("合法消息 200 且回显", ok.status === 200 && ok.json.message.name === "阿祖" && ok.json.message.text === "你好");
    const list = await req("GET", "/api/messages?since=0");
    check("拉取列表含刚发消息", list.status === 200 && list.json.messages.length >= 1);
    const since = await req("GET", `/api/messages?since=${ok.json.message.id}`);
    check("since 过滤掉旧消息", since.json.messages.every((m) => m.id > ok.json.message.id));

    console.log("输入校验：");
    const badJson = await req("POST", "/api/messages", "not-json");
    check("非 JSON 请求体 400", badJson.status === 400);
    const noName = await req("POST", "/api/messages", JSON.stringify({ name: "", text: "x" }));
    check("空昵称 400", noName.status === 400);
    const noText = await req("POST", "/api/messages", JSON.stringify({ name: "x", text: "  " }));
    check("空内容 400", noText.status === 400);

    const longName = "昵".repeat(50);
    const longText = "字".repeat(900);
    const cut = await req("POST", "/api/messages", JSON.stringify({ name: longName, text: longText }));
    check("昵称截断到 20 字", [...cut.json.message.name].length === 20);
    check("文本截断到 400 字", [...cut.json.message.text].length === 400);

    console.log("请求体上限：");
    const huge = JSON.stringify({ name: "x", text: "a".repeat(70 * 1024) });
    const tooBig = await req("POST", "/api/messages", huge, { "content-type": "application/json" });
    check("超 64KB 请求体 413", tooBig.status === 413, `实际 ${tooBig.status}`);
  } finally {
    child.kill();
    try { if (fs.existsSync(DATA)) fs.unlinkSync(DATA); } catch {}
  }

  if (failures) { console.log(`\n烟雾测试失败：${failures} 项。`); process.exit(1); }
  console.log("\n全部通过。");
})().catch((e) => { console.error("测试异常：", e.message); process.exit(1); });
