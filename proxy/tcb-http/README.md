# tcb-http · HTTP（Web）云函数：AI 代理流式（SSE）

## 定位

- 与上一级 `tcb/index.js`（事件函数，整段兜底）配套：事件函数网关缓冲完整 body，不支持 SSE；函数类型创建后不可与事件函数互转，所以流式另起这个 HTTP 函数，**不改旧函数**。
- 本包是 Web 函数形态：Node 原生 `http` 服务监听平台固定的 `0.0.0.0:9000`，向上游发 `stream:true`，`res.write` 分块回 `text/event-stream`。
- 额度池、冷却 20 分钟、Origin 放行、每日 40 次限额、单条 400 字、强度三档等口径与旧事件函数完全一致；Key 只留在服务器环境变量。

## 文件清单

| 文件 | 说明 |
| --- | --- |
| `index.js` | 服务入口：`GET /pool` 池状态自查；`POST /chat` SSE 流式对话 |
| `package.json` | 包描述，CommonJS 入口 `index.js` |
| `scf_bootstrap` | 启动脚本，无扩展名、LF 换行，内容 `#!/bin/bash` + `node index.js`，需可执行权限 |
| `cloudbaserc.json` | CLI 声明式部署配置：函数名 / HTTP 类型 / 运行时 / 网关路径 `/proxy2` / 匿名访问；不含模型 Key |
| `DEPLOY.md` | 控制台手动 / 本机 CLI / GitHub Actions 三条部署路线的逐步操作单、环境变量表、验收与排障 |

## 路由契约

### `GET /pool`（JSON，非流式）

返回 `{ "pool": [ { name, model, hasKey, usable, cooledUntil, why, fails }, … ], "today": 今日本来源已用次数, "limit": 每日限额 }`，不暴露 key；池状态口径与旧事件函数 `/proxy/pool` 一致，`today/limit` 为本函数新增的本地计数（非服务商账单余额）。

### `POST /chat`（SSE）

入参 JSON：

```json
{
  "messages": [{ "role": "system|user|assistant", "content": "…" }],
  "prefer": "硅基",          // 可选，厂商名包含匹配排前
  "effort": "low|medium|high" // 可选，映射 temperature
}
```

响应 `content-type: text/event-stream; charset=utf-8`，每帧一行 `data: <json>` 后空行：

| 帧 | 含义 |
| --- | --- |
| `{"p":"硅基流动","prefer":…,"effort":…}` | 首帧，标注本次是哪家额度答的（厂商名） |
| `{"t":"文本片段"}` | 增量文本，多条陆续到达，前端拼接 |
| `{"done":true}` | 上游结束，流收尾 |
| `{"e":"…"}` | 流中途出错；此前未写 SSE 头的错误直接回 JSON 错误体（4xx/5xx） |

### 群聊 `/messages`（门户内嵌班级群聊）

数据存 TCB 集合 `messages`，文档 `{id,name,content,at}`；鉴权与台账完全同口径（白名单 Origin 免令牌，其余须 `x-ledger-token`）。

| 方法与路径 | 说明 |
| --- | --- |
| `GET /messages` | 返回 `{ok:true,messages:[...]}`；带 `?since=<id>` 时只回 id 更大的增量，前端轮询用 |
| `POST /messages` | body `{name,content}`，服务端生成数字 `id`/`at`；name 空回落「同学」、截断 20，content trim 后空回 400、截断 400；返回 `{ok:true,message:{...}}` |
| `DELETE /messages/:id` | 留言管理删除，不存在回 404；返回 `{ok:true}` |

## 本地自测

```powershell
# 注入本机被 gitignore 的 Key（不要把明文写进仓库）
$cfg = Get-Content ..\tcb\config.json -Raw | ConvertFrom-Json
$env:SF_KEY = $cfg.envVariables.SF_KEY
node index.js
```

- `GET http://127.0.0.1:9000/pool` 看池状态。
- `POST http://127.0.0.1:9000/chat`，请求头 `Origin: https://medianigray.github.io`，看 `data:` 分块陆续到达而非整段一次性返回。
- 2026-11-29 本机自测：硅基流式多帧增量 + `done:true` 正常；`/chat` 非本站 Origin 403；OPTIONS 预检 204；其余四家本机未配 Key，`hasKey:false` 属预期。`/pool` 只读自查、不做 Origin 403（与旧函数一致），非本站也回 200 但 CORS 头不放行。

## 部署到 CloudBase（控制台，本人操作）

> 逐步照点清单（打包命令、环境变量表、地址填回哪两行、验收与排障）见同目录 [`DEPLOY.md`](./DEPLOY.md)。

1. 云开发控制台 → 云函数 → 新建云函数 → 类型选 **HTTP 云函数**。
2. 名称另起（如 `classCloudHttp`），运行时 **Node.js 18.x**，本地上传 zip。
3. 打包内容：`index.js`、`package.json`、`scf_bootstrap`（**打包文件本身，不要打包外层文件夹**）；确保 `scf_bootstrap` 是 LF 换行、有可执行权限。本机已预打 `deploy.zip`（同目录，被 gitignore，随源码重打），控制台上传直接选它即可。
4. 浏览器卡点（2026-11-29 实测）：内置产品浏览器 sandbox 下新版控制台新建下拉挂不上、create 路由重定向回列表，旧版登录态未同步；需在桌面真实浏览器登录控制台操作，或装 CloudBase CLI 扫码授权后部署。
5. 函数配置 → 环境变量，配与旧 `proxy` 相同的变量：`SF_KEY`（可选 `SF_KEY_FALLBACK` 硅基第二把兜底）/ `BL_KEY` / `QF_KEY` / `MS_KEY` / `AI_KEY` / `AI_POOL`；`AI_POOL` 一旦存在即整体覆盖默认池。其余四家明文本机未存，需从旧 `proxy` 逐项核对；可先只配 `SF_KEY` 单家兜底。
6. HTTP 访问服务给新函数配挂载路径（如 `/proxy2`），拿到完整访问地址。
7. 主站前端 reader 已前置：聊天 SSE 地址填 `AI_BACKEND_STREAM`（`<根地址>/chat`），池状态/用量地址填 `BACKEND_STREAM`（`<根地址>`，不含 `/pool`）；两常量留空时回退旧事件函数整段链路，旧函数 `/proxy` 保留兜底，不删。

## 边界与未做

- **已上线（2026-12-01）**：函数 `classCloudHttp` 挂 `/proxy2`，五家纯 Key 已配、`/pool` 与 `/chat` SSE 实测通过；主站 `AI_BACKEND_STREAM` / `BACKEND_STREAM` 已填新函数地址。旧事件函数 `proxy` 保留整段兜底，常量清空即回退。`AI_POOL` 未通过 CLI 下发（JSON 串被二次解析报错），走代码内置默认池；详见 DEPLOY.md。
- **台账/归档写回（#189，已上线）**：`ledger.js` 挂 `/ledger`、`/handover`，存储 mem/tcb双实现。写回鉴权两档：白名单 Origin（本站 / 本机调试）免令牌放行；其余来源仍须带正确 `x-ledger-token`，令牌留作外部直连备用。
- **门户群聊（已上线）**：`messages.js` 挂 `/messages`，集合 `messages` 与 `ledger`/`handover` 一并在 `TcbStore` 启动时 ensure 建表。静态站无 WebSocket，前端每 3.5s 带 `since` 轮询增量、页面隐藏暂停，约 3 秒内可见；昵称存 `localStorage`，无登录态、不区分自己/他人气泡。`DELETE /messages/:id` 供留言管理，前端暂不暴露删除按钮。
