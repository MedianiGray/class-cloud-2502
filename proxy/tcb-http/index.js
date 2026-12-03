/**
 * 班级云库 · HTTP（Web）云函数：AI 代理流式（SSE）转发 + 额度池状态自查
 *
 * 与同目录上一级 tcb/index.js（事件函数，整段兜底）的关系：
 *   - tcb/index.js 是事件函数，exports.main 返回整段对象，网关缓冲 body，不支持 SSE；
 *     函数类型创建后不可与事件函数互转，所以流式另起这个 HTTP 函数，不改旧函数。
 *   - 本文件是 Web 函数形态：Node 原生 http 服务监听平台固定的 9000 端口，
 *     向上游发 stream:true，res.write 分块回 text/event-stream。
 *
 * 路由（平台会剥掉挂载前缀，函数内只认下面这些路径）：
 *   GET  /pool   额度池状态自查（不暴露 key），口径与旧事件函数一致
 *   POST /chat   SSE 流式对话；入参 {messages:[{role,content}], prefer?, effort?}
 *
 * ── 部署（控制台，本人操作）──────────────────────────────────
 * 1. 云开发控制台 → 云函数 → 新建云函数 → 类型选「HTTP 云函数」
 * 2. 名称另起（如 classCloudHttp），运行时 Node.js 18.x，本地上传 zip
 * 3. 打包内容：index.js、package.json、scf_bootstrap（不要打包外层文件夹）
 * 4. 函数配置 → 环境变量，配与旧 proxy 相同的六组：SF_KEY / BL_KEY / QF_KEY /
 *    MS_KEY / AI_KEY / AI_POOL；AI_POOL 存在即整体覆盖默认池
 * 5. HTTP 访问服务给新函数配挂载路径（如 /proxy2），拿到完整访问地址
 * 6. 前端再接增量 reader；旧事件函数 /proxy 保留作整段兜底
 *
 * ── 本地自测 ────────────────────────────────────────────────
 *   SF_KEY=sk-… node index.js
 *   浏览器/curl 开 http://127.0.0.1:9000/pool 看池状态；
 *   POST http://127.0.0.1:9000/chat 看 data: 分块陆续到达。
 *
 * 安全口径与旧函数一致：key 只留在服务器；CORS + Origin 只放行本站与本机；
 * 每来源每天 40 次、单条 400 字；余额不足只报错，不静默转付费模型。
 */

const ledgerMod = require("./ledger");
const messagesMod = require("./messages");
// 台账/归档 service 单例：LEDGER_STORAGE=mem 走内存（默认/本地），tcb 走 node-sdk 集合
const ledgerService = ledgerMod.createLedgerService(ledgerMod.createStore());
// 门户群聊 service 单例：复用同一存储适配，集合 messages
const messageService = messagesMod.createMessageService(ledgerMod.createStore());

const SF_KEY_FALLBACK = ""; // 想直接写死就填 sk-…，留空则读环境变量

/* ── 免费额度池：多家排队，谁还能用就用谁（与旧事件函数同口径） ── */
const COOL_MS = 20 * 60 * 1000;   // 额度用完冷却 20 分钟再回来试
const poolState = new Map();      // name -> { until, why, fails }

function envPool() {
  const raw = (process.env.AI_POOL || "").trim();
  if (raw) {
    try {
      const arr = JSON.parse(raw);
      if (Array.isArray(arr) && arr.length) {
        return arr.filter(function (p) {
          return p && p.base && p.model;
        }).map(function (p) {
          return {
            name: String(p.name || p.base),
            base: String(p.base).replace(/\/+$/, ""),
            model: String(p.model),
            keys: Array.isArray(p.keys) ? p.keys : (p.key ? ["AI_KEY"] : ["AI_KEY"])
          };
        });
      }
    } catch (e) {}
  }
  const list = [];
  list.push({ name: "硅基流动", base: "https://api.siliconflow.cn/v1", model: "Qwen/Qwen2.5-7B-Instruct", keys: ["SF_KEY", "SF_KEY_FALLBACK"] });
  list.push({ name: "阿里百炼", base: "https://dashscope.aliyuncs.com/compatible-mode/v1", model: "qwen3.8-flash", keys: ["BL_KEY"], bodyExtra: { enable_thinking: false } });
  list.push({ name: "百度千帆", base: "https://qianfan.baidubce.com/v2", model: "ernie-5.5-flash-preview", keys: ["QF_KEY"] });
  list.push({ name: "魔搭 ModelScope", base: "https://api-inference.modelscope.cn/v1", model: "Qwen/Qwen3.5-27B", keys: ["MS_KEY"] });
  list.push({ name: "智谱 GLM", base: "https://open.bigmodel.cn/api/paas/v4", model: "glm-4-flash", keys: ["AI_KEY"] });
  if (process.env.AI_BASE || process.env.AI_MODEL) {
    list.unshift({
      name: "自定义",
      base: (process.env.AI_BASE || "https://open.bigmodel.cn/api/paas/v4").trim().replace(/\/+$/, ""),
      model: (process.env.AI_MODEL || "glm-4-flash").trim(),
      keys: ["AI_KEY", "SF_KEY"]
    });
  }
  return list;
}

function keyOf(p) {
  for (let i = 0; i < p.keys.length; i++) {
    const v = (process.env[p.keys[i]] || (p.keys[i] === "SF_KEY_FALLBACK" ? SF_KEY_FALLBACK : "") || "").trim();
    if (v) return v;
  }
  return "";
}

function coolDown(p, why) {
  const old = poolState.get(p.name) || { fails: 0 };
  poolState.set(p.name, { until: Date.now() + COOL_MS, why: why, fails: (old.fails || 0) + 1 });
}

function pickPool() {
  const all = envPool();
  const now = Date.now();
  const ready = [];
  for (let i = 0; i < all.length; i++) {
    const p = all[i];
    if (!keyOf(p)) continue;
    const st = poolState.get(p.name);
    if (st && st.until > now) continue;
    ready.push(p);
  }
  return { all: all, ready: ready };
}

function poolStatus() {
  const now = Date.now();
  return envPool().map(function (p) {
    const st = poolState.get(p.name) || {};
    return {
      name: p.name,
      model: p.model,
      hasKey: !!keyOf(p),
      usable: !!keyOf(p) && !(st.until > now),
      cooledUntil: st.until > now ? new Date(st.until).toISOString() : null,
      why: st.why || null,
      fails: st.fails || 0
    };
  });
}

/* ── 来源放行与限额（与旧事件函数同口径） ── */
const ALLOWED_ORIGINS = [
  "https://medianigray.github.io",
  "http://127.0.0.1:8766",
  "http://localhost:8766"
];

const DAILY_LIMIT = 40;
const hits = new Map();

function corsFor(origin) {
  const ok = ALLOWED_ORIGINS.indexOf(origin) >= 0;
  return {
    "access-control-allow-origin": ok ? origin : ALLOWED_ORIGINS[0],
    "access-control-allow-headers": "content-type,authorization,x-ledger-token",
    "access-control-allow-methods": "GET,POST,DELETE,OPTIONS",
    "access-control-allow-credentials": "true",
    "vary": "origin"
  };
}

function todayKey(origin) {
  const d = new Date();
  return origin + "|" + d.getUTCFullYear() + "-" + (d.getUTCMonth() + 1) + "-" + d.getUTCDate();
}

function readBody(req) {
  return new Promise(function (resolve, reject) {
    let raw = "";
    req.on("data", function (c) {
      raw += c;
      if (raw.length > 20000) { reject(new Error("body too large")); req.destroy(); }
    });
    req.on("end", function () { resolve(raw); });
    req.on("error", reject);
  });
}

function sendJson(res, status, obj, cors) {
  const headers = Object.assign({
    "content-type": "application/json; charset=utf-8",
    "cache-control": "no-store"
  }, cors || {});
  res.writeHead(status, headers);
  res.end(typeof obj === "string" ? obj : JSON.stringify(obj));
}

/* SSE 推一条事件对象；末尾空行是 SSE 帧分隔 */
function sse(res, obj) {
  res.write("data: " + JSON.stringify(obj) + "\n\n");
}

/* 从上游 SSE 文本帧里取增量文本；兼容 OpenAI 兼容接口的 delta.content 与个别 message.content */
function extractDelta(json) {
  const c = json && json.choices && json.choices[0];
  if (!c) return "";
  const d = c.delta;
  if (d && typeof d.content === "string") return d.content;
  if (c.message && typeof c.message.content === "string") return c.message.content;
  return "";
}

/* ── 流式对话 ── */
async function handleChatStream(req, res, origin, cors) {
  if ((req.method || "GET").toUpperCase() !== "POST") {
    return sendJson(res, 405, { e: "method not allowed" }, cors);
  }
  if (ALLOWED_ORIGINS.indexOf(origin) < 0) {
    return sendJson(res, 403, { e: "origin not allowed" }, cors);
  }

  const k = todayKey(origin);
  const n = (hits.get(k) || 0) + 1;
  if (n > DAILY_LIMIT) {
    return sendJson(res, 429, { e: "今天这台设备问得太多了，明天再来，或者先用离线规则。" }, cors);
  }

  let body = {};
  try {
    body = JSON.parse(await readBody(req) || "{}");
  } catch (e) {
    return sendJson(res, 400, { e: "body 不是 JSON" }, cors);
  }

  const msgs = Array.isArray(body.messages) ? body.messages : [];
  const clean = msgs.slice(-6).map(function (m) {
    return {
      role: m && m.role === "assistant" ? "assistant" : (m && m.role === "system" ? "system" : "user"),
      content: String((m && m.content) || "").slice(0, 400)
    };
  });
  if (!clean.length) {
    return sendJson(res, 400, { e: "没有 messages" }, cors);
  }

  const prefer = String(body.prefer || "").trim();
  const EFFORT = { low: 0.2, medium: 0.3, high: 0.8 };
  let temperature = 0.3;
  if (typeof body.temperature === "number" && body.temperature >= 0 && body.temperature <= 1) temperature = body.temperature;
  else if (EFFORT[body.effort]) temperature = EFFORT[body.effort];

  const picked = pickPool();
  if (!picked.all.some(keyOf)) {
    return sendJson(res, 500, { e: "服务器上没配任何模型 key，去云函数环境变量里加 AI_KEY 或 SF_KEY" }, cors);
  }
  if (!picked.ready.length) {
    const st = poolStatus();
    const why = st.map(function (x) { return x.name + "：" + (x.why || (x.hasKey ? "冷却中" : "没 key")); }).join("；");
    return sendJson(res, 503, { e: "所有免费额度暂时都不可用（" + why + "），冷却 20 分钟后会自动恢复。" }, cors);
  }

  let ready = picked.ready.slice();
  if (prefer) {
    const pl = prefer.toLowerCase();
    ready.sort(function (a, b) {
      const am = a.name.toLowerCase().indexOf(pl) >= 0 ? 0 : 1;
      const bm = b.name.toLowerCase().indexOf(pl) >= 0 ? 0 : 1;
      return am - bm;
    });
  }

  const errs = [];
  for (let i = 0; i < ready.length; i++) {
    const p = ready[i];
    const key = keyOf(p);
    let upstream;
    try {
      upstream = await fetch(p.base + "/chat/completions", {
        method: "POST",
        headers: { "content-type": "application/json", "authorization": "Bearer " + key },
        body: JSON.stringify(Object.assign({
          model: p.model,
          temperature: temperature,
          max_tokens: 240,
          messages: clean,
          stream: true
        }, p.bodyExtra || {})),
        signal: AbortSignal.timeout(12000)
      });
    } catch (e) {
      errs.push(p.name + " 连不上");
      continue; // 超时/网络问题：不拉黑，换下一家
    }

    if (!upstream.ok) {
      let t = "";
      try { t = (await upstream.text()).slice(0, 120); } catch (e) {}
      if (upstream.status === 401 || upstream.status === 402 || upstream.status === 403 || upstream.status === 429) {
        const why = upstream.status === 402 || /insufficient|30001/i.test(t)
          ? "免费额度已用完"
          : (upstream.status === 429 ? "被限流" : "key 或模型不可用");
        coolDown(p, why);
      }
      errs.push(p.name + "(" + upstream.status + ")");
      continue;
    }

    /* 先攒上游流的前几个帧，确认能拿到有效增量，再写 SSE 头；
       这样首块为空的推理型模型还能换下一家，不至于头已发出却断流。 */
    const reader = upstream.body.getReader();
    const decoder = new TextDecoder();
    let buf = "";
    let sentHeader = false;
    let gotAny = false;

    async function pump() {
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buf += decoder.decode(value, { stream: true });
        let nl;
        while ((nl = buf.indexOf("\n")) >= 0) {
          const line = buf.slice(0, nl).trim();
          buf = buf.slice(nl + 1);
          if (!line || line.indexOf("data:") !== 0) continue;
          const payload = line.slice(5).trim();
          if (payload === "[DONE]") { return; }
          let json;
          try { json = JSON.parse(payload); } catch (e) { continue; }
          const delta = extractDelta(json);
          if (!delta) continue;
          gotAny = true;
          if (!sentHeader) {
            res.writeHead(200, Object.assign({
              "content-type": "text/event-stream; charset=utf-8",
              "cache-control": "no-store",
              "x-accel-buffering": "no"
            }, cors));
            sse(res, { p: p.name, prefer: prefer || null, effort: body.effort || "medium" });
            sentHeader = true;
          }
          sse(res, { t: delta });
        }
      }
    }

    try {
      await pump();
    } catch (e) {
      errs.push(p.name + " 流中断");
      try { reader.cancel(); } catch (e2) {}
      if (sentHeader) { sse(res, { e: "上游流中断" }); res.end(); return; }
      continue;
    }

    if (!gotAny) {
      try { reader.cancel(); } catch (e2) {}
      errs.push(p.name + " 空回复");
      continue; // 首块空：还没写头，换下一家
    }

    sse(res, { done: true });
    res.end();
    hits.set(k, n); // 成功出流才记一次用量
    return;
  }

  return sendJson(res, 502, {
    e: "免费额度池里的几家都没答上来：" + errs.join("；") + "。过 20 分钟会自动重试，或先用离线规则。"
  }, cors);
}

/* ── 路由 ── */
const server = require("node:http").createServer(async function (req, res) {
  const origin = (req.headers.origin || req.headers.Origin || "");
  const cors = corsFor(origin);
  const url = new URL(req.url || "/", "http://localhost");
  const path = url.pathname.toLowerCase();

  if ((req.method || "").toUpperCase() === "OPTIONS") {
    res.writeHead(204, cors);
    res.end();
    return;
  }

  try {
    if (path.indexOf("/pool") >= 0 && (req.method || "GET").toUpperCase() === "GET") {
      return sendJson(res, 200, { pool: poolStatus(), today: hits.get(todayKey(origin)) || 0, limit: DAILY_LIMIT }, cors);
    }
    if (path.indexOf("/chat") >= 0) {
      return await handleChatStream(req, res, origin, cors);
    }
    if (path.indexOf("/ledger") === 0 || path.indexOf("/handover") === 0) {
      return ledgerMod.handleLedger({
        req, res, url, readBody, sendJson, cors, service: ledgerService,
        allowedOrigins: ALLOWED_ORIGINS
      });
    }
    if (path.indexOf("/messages") === 0) {
      return messagesMod.handleMessages({
        req, res, url, readBody, sendJson, cors, service: messageService,
        allowedOrigins: ALLOWED_ORIGINS
      });
    }
    return sendJson(res, 404, { e: "not found" }, cors);
  } catch (e) {
    try { sendJson(res, 500, { e: "服务器内部错误：" + (e && e.message) }, cors); } catch (e2) {}
  }
});

const PORT = 9000;
const HOST = "0.0.0.0";
server.listen(PORT, HOST, function () {
  console.log("class-cloud-http listening on http://" + HOST + ":" + PORT);
});
