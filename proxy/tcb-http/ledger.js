/**
 * 班级云库 · 台账 / 归档在线存储（#189）
 *
 * 三层分离，便于不依赖真实云连接做本地单测：
 *   1. 存储适配层 store：MemStore（内存，零依赖，本地测试/默认）
 *      与 TcbStore（动态 require @cloudbase/node-sdk，线上操作文档集合）；
 *   2. 业务层 createLedgerService(store)：纯逻辑，字段校验 / 状态轮转 / 截断；
 *   3. HTTP 层 handleLedger：把路由映射到 service，写入口走令牌（默认安全）。
 *
 * 安全口径：浏览器不下发数据库 SDK / 连接串；集合权限「所有用户不可读写」，
 * 仅函数内管理端访问。GET 只读可用；写入口按来源分两档：
 *   - 白名单 Origin（本站 GitHub Pages / 本机调试）免令牌放行，设备端无需填令牌；
 *   - 其余来源（外部直连、无 Origin 的脚本）仍须带正确 x-ledger-token。
 * 注意：Origin 头可被脚本伪造，白名单只挡「随手外部直连」，不防刻意伪造；
 * 台账/交接为非敏感数据、单人维护阶段，故采用这一档偏弱的放行。
 * 写令牌 LEDGER_TOKEN 为空且来源不在白名单时，写接口默认拒绝。
 *
 * 集合：ledger（台账条目）、handover（归档勾选，单文档 {id:"singleton",map:{}}）。
 */

const VALID_STATUS = ["todo", "doing", "done"];
const LIMITS = { item: 100, note: 200, no: 20, name: 20 };

/* ============ 1. 存储适配层 ============ */

function createMemStore() {
  const tables = new Map();
  function table(coll) {
    if (!tables.has(coll)) tables.set(coll, new Map());
    return tables.get(coll);
  }
  return {
    kind: "mem",
    async all(coll) { return [...table(coll).values()]; },
    async insert(coll, doc) { table(coll).set(String(doc.id), doc); return doc; },
    async update(coll, id, patch) {
      const t = table(coll);
      const cur = t.get(String(id));
      if (!cur) return null;
      const next = Object.assign({}, cur, patch);
      t.set(String(id), next);
      return next;
    },
    async remove(coll, id) { return table(coll).delete(String(id)); },
    async upsert(coll, doc) { table(coll).set(String(doc.id), doc); return doc; },
    async replace(coll, doc) { table(coll).set(String(doc.id), doc); return doc; }
  };
}

function createTcbStore() {
  // 仅线上被选中时才 require；本地没装 node-sdk 不影响其余代码与测试。
  let tcb;
  try { tcb = require("@cloudbase/node-sdk"); }
  catch (e) { throw new Error("缺少 @cloudbase/node-sdk，无法使用云端存储"); }
  const app = tcb.init({ env: process.env.TCB_ENV_ID || process.env.ENV_ID });
  const db = app.database();
  const _ = db.command;

  // 惰性建集合：函数运行角色若有管理权限则首次访问自动建表；
  // 已存在或无权限都吞掉错误，交由后续读写把真实状态暴露出来，不阻断启动。
  let ensurePromise = null;
  function ensure() {
    if (!ensurePromise) {
      ensurePromise = (async () => {
        for (const coll of ["ledger", "handover", "messages"]) {
          try {
            if (typeof db.createCollection === "function") await db.createCollection(coll);
          } catch (e) {
            /* 集合已存在 / 角色无建表权限：忽略，回退到控制台手动建集合 */
          }
        }
      })();
    }
    return ensurePromise;
  }

  return {
    kind: "tcb",
    async all(coll) {
      await ensure();
      const MAX = 1000;
      const res = await db.collection(coll).limit(MAX).get();
      return res.data || [];
    },
    async insert(coll, doc) { await ensure(); await db.collection(coll).add(doc); return doc; },
    async update(coll, id, patch) {
      await ensure();
      const res = await db.collection(coll).where({ id: String(id) }).update(patch);
      return res.updated ? patch : null;
    },
    async remove(coll, id) {
      await ensure();
      const res = await db.collection(coll).where({ id: String(id) }).remove();
      return (res.deleted || 0) > 0;
    },
    async upsert(coll, doc) {
      await ensure();
      const exist = await db.collection(coll).where({ id: String(doc.id) }).get();
      if ((exist.data || []).length) await db.collection(coll).where({ id: String(doc.id) }).update(doc);
      else await db.collection(coll).add(doc);
      return doc;
    },
    // 单文档整体替换：update 对嵌套对象是合并语义，清空子键需先删后插。
    async replace(coll, doc) {
      await ensure();
      await db.collection(coll).where({ id: String(doc.id) }).remove();
      await db.collection(coll).add(doc);
      return doc;
    }
  };
}

function createStore() {
  const mode = (process.env.LEDGER_STORAGE || "mem").toLowerCase();
  if (mode === "tcb") return createTcbStore();
  return createMemStore();
}

/* ============ 2. 业务层 ============ */

function createLedgerService(store) {
  function cleanEntry(input, fallbackId) {
    const id = String(input.id != null ? input.id : fallbackId);
    const no = String(input.no == null ? "" : input.no).replace(/\D/g, "").slice(0, LIMITS.no);
    const item = String(input.item == null ? "" : input.item).trim().slice(0, LIMITS.item);
    const note = String(input.note == null ? "" : input.note).trim().slice(0, LIMITS.note);
    let status = String(input.status || "todo");
    if (VALID_STATUS.indexOf(status) < 0) status = "todo";
    const at = Number(input.at) || Date.now();
    return { id, no, item, note, status, at };
  }

  return {
    async list() { return store.all("ledger"); },

    async add(input) {
      const list = await store.all("ledger");
      // 服务端生成 id：取当前最大时间戳，避免多端同毫秒冲突
      let id = Date.now();
      const ids = new Set(list.map((x) => Number(x.id)));
      while (ids.has(id)) id++;
      const entry = cleanEntry(input, id);
      if (!entry.item) throw httpError(400, "事项内容不能为空");
      await store.insert("ledger", entry);
      return entry;
    },

    async setStatus(id, status) {
      if (VALID_STATUS.indexOf(status) < 0) throw httpError(400, "状态取值非法");
      const next = await store.update("ledger", id, { status });
      if (!next) throw httpError(404, "台账条目不存在");
      return next;
    },

    async remove(id) {
      const ok = await store.remove("ledger", id);
      if (!ok) throw httpError(404, "台账条目不存在");
      return { ok: true };
    },

    async getHandover() {
      const docs = await store.all("handover");
      const singleton = docs.find((d) => d.id === "singleton");
      return (singleton && singleton.map) || {};
    },

    async saveHandover(map) {
      const clean = {};
      if (map && typeof map === "object") {
        for (const k of Object.keys(map)) {
          if (map[k]) clean[String(k)] = true;
        }
      }
      await store.replace("handover", { id: "singleton", map: clean });
      return clean;
    }
  };
}

function httpError(status, message) {
  const e = new Error(message);
  e.statusCode = status;
  return e;
}

/* ============ 3. HTTP 层 ============ */

function handleLedger(deps) {
  const { req, res, url, readBody, sendJson, cors } = deps;
  const service = deps.service;
  const allowedOrigins = deps.allowedOrigins || [];
  const method = (req.method || "GET").toUpperCase();
  const segments = url.pathname.split("/").filter(Boolean); // e.g. ["ledger","123","status"]
  const resource = segments[0];

  function canWrite() {
    const origin = String(req.headers.origin || "").replace(/\/+$/, "");
    // 本站来源免令牌放行；Origin 可被脚本伪造，仅作弱防护（见文件头安全口径）
    if (allowedOrigins.indexOf(origin) >= 0) return true;
    const token = process.env.LEDGER_TOKEN || "";
    if (!token) return false; // 未配令牌：非本站来源默认不开放写入
    return req.headers["x-ledger-token"] === token;
  }

  return (async () => {
    if (resource === "ledger") {
      if (method === "GET" && segments.length === 1) {
        return sendJson(res, 200, { ok: true, ledger: await service.list() }, cors);
      }
      if (!canWrite()) return sendJson(res, 403, { e: "写入未开放或写令牌不正确" }, cors);

      if (method === "POST" && segments.length === 1) {
        const body = JSON.parse((await readBody(req)) || "{}");
        return sendJson(res, 200, { ok: true, entry: await service.add(body) }, cors);
      }
      // POST /ledger/:id/status
      if (method === "POST" && segments[2] === "status") {
        const body = JSON.parse((await readBody(req)) || "{}");
        const entry = await service.setStatus(segments[1], String(body.status));
        return sendJson(res, 200, { ok: true, entry }, cors);
      }
      // DELETE /ledger/:id
      if (method === "DELETE" && segments.length === 2) {
        return sendJson(res, 200, await service.remove(segments[1]), cors);
      }
    }

    if (resource === "handover") {
      if (method === "GET" && segments.length === 1) {
        return sendJson(res, 200, { ok: true, handover: await service.getHandover() }, cors);
      }
      if (method === "POST" && segments.length === 1) {
        if (!canWrite()) return sendJson(res, 403, { e: "写入未开放或写令牌不正确" }, cors);
        const body = JSON.parse((await readBody(req)) || "{}");
        return sendJson(res, 200, { ok: true, handover: await service.saveHandover(body.map) }, cors);
      }
    }

    return sendJson(res, 404, { e: "台账接口不存在" }, cors);
  })().catch((e) => {
    const status = e.statusCode || (e instanceof SyntaxError ? 400 : 500);
    return sendJson(res, status, { e: e.message || "台账服务错误" }, cors);
  });
}

module.exports = {
  createStore,
  createMemStore,
  createTcbStore,
  createLedgerService,
  handleLedger,
  httpError,
  VALID_STATUS
};
