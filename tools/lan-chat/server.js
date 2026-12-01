#!/usr/bin/env node
/**
 * 局域网聊天室 · 零依赖中继服务
 *
 * 同时做两件事：
 *   1. 托管同目录 public/index.html（聊天室页面，http 同源打开，无混合内容问题）；
 *   2. 提供内存消息板接口：GET /api/messages 拉取，POST /api/messages 提交。
 *
 * 只用 Node 内置模块，不装第三方包。消息默认落盘到同目录 data.json（可改），
 * 重启后读回；仅在同一局域网内使用，不做账号鉴权，不要往公网暴露端口。
 *
 * 启动：node server.js   （端口可用环境变量 PORT 覆盖，默认 8788）
 */
"use strict";

const http = require("node:http");
const fs = require("node:fs");
const path = require("node:path");
const os = require("node:os");

const PORT = Number(process.env.PORT) || 8788;
const PUBLIC_DIR = path.join(__dirname, "public");
const DATA_FILE = path.join(__dirname, "data.json");
const MAX_MESSAGES = 200;      // 内存与落盘保留的最近条数
const MAX_NAME = 20;
const MAX_TEXT = 400;

let messages = [];
let nextId = 1;

// ---- 启动时读回历史消息（文件损坏则从空板开始，不阻塞启动）----
function loadHistory() {
  try {
    if (fs.existsSync(DATA_FILE)) {
      const raw = JSON.parse(fs.readFileSync(DATA_FILE, "utf8"));
      if (Array.isArray(raw)) {
        messages = raw.slice(-MAX_MESSAGES);
        nextId = messages.reduce((max, m) => Math.max(max, Number(m.id) || 0), 0) + 1;
      }
    }
  } catch (e) {
    console.warn("历史消息读取失败，按空板启动：", e.message);
    messages = [];
    nextId = 1;
  }
}

function persist() {
  try {
    fs.writeFileSync(DATA_FILE, JSON.stringify(messages), "utf8");
  } catch (e) {
    console.warn("消息落盘失败（不影响本次收发）：", e.message);
  }
}

function sendJson(res, status, obj) {
  const body = JSON.stringify(obj);
  res.writeHead(status, {
    "content-type": "application/json; charset=utf-8",
    "cache-control": "no-store"
  });
  res.end(body);
}

function readBody(req) {
  return new Promise((resolve, reject) => {
    let size = 0;
    const chunks = [];
    req.on("data", (c) => {
      size += c.length;
      if (size > 64 * 1024) {
        const err = new Error("请求体超过 64KB 上限");
        err.statusCode = 413;
        req.pause(); // 停止继续投递，避免内存继续增长；交由上层发 413 后正常关闭
        reject(err);
        return;
      }
      chunks.push(c);
    });
    req.on("end", () => resolve(Buffer.concat(chunks).toString("utf8")));
    req.on("error", reject);
  });
}

// 取本机内网 IPv4，便于打印手机/其他电脑访问地址
function lanAddresses() {
  const nets = os.networkInterfaces();
  const out = [];
  for (const name of Object.keys(nets)) {
    for (const it of nets[name] || []) {
      if (it.family === "IPv4" && !it.internal && !it.address.startsWith("169.254.")) out.push(it.address);
    }
  }
  return out;
}

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".ico": "image/x-icon"
};

function serveStatic(res, urlPath) {
  let rel = urlPath === "/" ? "index.html" : urlPath.replace(/^\/+/, "");
  const fp = path.join(PUBLIC_DIR, rel);
  if (fp !== PUBLIC_DIR && !fp.startsWith(PUBLIC_DIR + path.sep)) {
    sendJson(res, 403, { e: "forbidden" });
    return;
  }
  fs.readFile(fp, (err, buf) => {
    if (err) { sendJson(res, 404, { e: "not found" }); return; }
    const ext = path.extname(fp).toLowerCase();
    res.writeHead(200, { "content-type": MIME[ext] || "application/octet-stream", "cache-control": "no-store" });
    res.end(buf);
  });
}

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url, "http://localhost");
  const route = url.pathname;

  try {
    if (route === "/api/messages" && req.method === "GET") {
      const since = Number(url.searchParams.get("since")) || 0;
      const list = messages.filter((m) => m.id > since);
      return sendJson(res, 200, { ok: true, messages: list, serverTime: Date.now() });
    }

    if (route === "/api/messages" && req.method === "POST") {
      const raw = await readBody(req);
      let body;
      try { body = JSON.parse(raw || "{}"); } catch (e) { return sendJson(res, 400, { e: "body 不是 JSON" }); }
      const name = String(body.name || "").trim().slice(0, MAX_NAME);
      const text = String(body.text || "").trim().slice(0, MAX_TEXT);
      if (!name) return sendJson(res, 400, { e: "昵称不能为空" });
      if (!text) return sendJson(res, 400, { e: "内容不能为空" });

      const msg = { id: nextId++, name, text, ts: Date.now() };
      messages.push(msg);
      if (messages.length > MAX_MESSAGES) messages = messages.slice(-MAX_MESSAGES);
      persist();
      return sendJson(res, 200, { ok: true, message: msg });
    }

    if (route.startsWith("/api/")) return sendJson(res, 404, { e: "接口不存在" });

    if (req.method === "GET") return serveStatic(res, route);
    return sendJson(res, 405, { e: "method not allowed" });
  } catch (e) {
    return sendJson(res, e.statusCode || 500, { e: e.message || "服务器错误" });
  }
});

loadHistory();
server.listen(PORT, "0.0.0.0", () => {
  console.log("局域网聊天室中继已启动");
  console.log(`本机访问：   http://localhost:${PORT}/`);
  const lans = lanAddresses();
  if (lans.length) {
    console.log("局域网访问（同 WiFi 的手机 / 电脑打开）：");
    lans.forEach((ip) => console.log(`             http://${ip}:${PORT}/`));
  }
  console.log("按 Ctrl+C 退出；消息落盘在 data.json。");
});
