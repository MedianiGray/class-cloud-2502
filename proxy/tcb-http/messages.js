/**
 * 班级云库 · 门户在线群聊 / 留言（#190 消息）
 *
 * 让同学打开门户网页就能直接聊，不依赖同 WiFi、不另起中继。
 * 存储与鉴权完全复用台账（ledger.js）已验证的口径：
 *   - 存储适配：MemStore（本地/默认）与 TcbStore（线上 node-sdk），集合 messages；
 *   - 写入口两档：白名单 Origin（本站 GitHub Pages / 本机调试）免令牌放行，
 *     其余来源（外部直连、无 Origin 脚本）仍须带正确 x-ledger-token。
 *
 * 形态说明：静态站 + HTTP 函数无 WebSocket，前端用「定时拉 since 增量」做准实时。
 * 消息文档：{ id, name, content, at }；服务端生成 id（同毫秒自增）与 at。
 */

const LIMITS = { name: 20, content: 400 };

/* ============ 业务层（纯逻辑，便于不连云做单测） ============ */

function createMessageService(store) {
  return {
    async list(sinceId) {
      const all = await store.all("messages");
      const since = Number(sinceId);
      if (!Number.isFinite(since) || since <= 0) return all;
      return all.filter(function (m) { return Number(m.id) > since; });
    },

    async add(input) {
      const list = await store.all("messages");
      // 服务端生成 id：取当前时间戳，同毫秒冲突自增，避免多端撞 id
      let id = Date.now();
      const ids = new Set(list.map(function (x) { return Number(x.id); }));
      while (ids.has(id)) id++;

      const rawName = String((input && input.name) == null ? "" : input.name).trim();
      const name = (rawName || "同学").slice(0, LIMITS.name);
      const content = String((input && input.content) == null ? "" : input.content).trim().slice(0, LIMITS.content);
      if (!content) throw httpError(400, "消息内容不能为空");

      const msg = { id: String(id), name: name, content: content, at: Date.now() };
      await store.insert("messages", msg);
      return msg;
    },

    async remove(id) {
      const ok = await store.remove("messages", String(id));
      if (!ok) throw httpError(404, "消息不存在");
      return { ok: true };
    }
  };
}

function httpError(status, message) {
  const e = new Error(message);
  e.statusCode = status;
  return e;
}

/* ============ HTTP 层 ============ */

function handleMessages(deps) {
  const { req, res, url, readBody, sendJson, cors } = deps;
  const service = deps.service;
  const allowedOrigins = deps.allowedOrigins || [];
  const method = (req.method || "GET").toUpperCase();

  function canWrite() {
    const origin = String(req.headers.origin || "").replace(/\/+$/, "");
    if (allowedOrigins.indexOf(origin) >= 0) return true; // 本站来源免令牌
    const token = process.env.LEDGER_TOKEN || "";
    if (!token) return false;
    return req.headers["x-ledger-token"] === token;
  }

  return (async () => {
    if (method === "GET") {
      const messages = await service.list(url.searchParams.get("since"));
      return sendJson(res, 200, { ok: true, messages: messages }, cors);
    }
    if (method === "POST") {
      if (!canWrite()) return sendJson(res, 403, { e: "写入未开放或写令牌不正确" }, cors);
      const body = JSON.parse((await readBody(req)) || "{}");
      return sendJson(res, 200, { ok: true, message: await service.add(body) }, cors);
    }
    if (method === "DELETE") {
      if (!canWrite()) return sendJson(res, 403, { e: "写入未开放或写令牌不正确" }, cors);
      const segId = url.pathname.split("/").filter(Boolean)[1];
      return sendJson(res, 200, await service.remove(segId), cors);
    }
    return sendJson(res, 405, { e: "method not allowed" }, cors);
  })().catch((e) => {
    const status = e.statusCode || (e instanceof SyntaxError ? 400 : 500);
    return sendJson(res, status, { e: e.message || "消息服务错误" }, cors);
  });
}

module.exports = {
  createMessageService,
  handleMessages,
  httpError,
  LIMITS
};
