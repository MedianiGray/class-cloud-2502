# 部署操作单 · 新 HTTP 流式函数（#188）

> 代码与前端 reader 已前置上线；本单只覆盖「在腾讯云新建函数 → 上传包 → 配变量 → 挂路径 → 地址填回主站」。
> 账号登录、实名、付款、证书由本人在浏览器/官方流程办理，脚本不代办。控制台菜单名与位置以当前界面为准，步骤基于 2026-11-29 实测与代码现状。

## 1. 准备代码包

目录 `proxy/tcb-http/` 三个文件：`index.js`、`package.json`、`scf_bootstrap`。`deploy.zip` 被 gitignore，clone 后需重打。

Linux / Mac / WSL：

```bash
cd proxy/tcb-http
chmod +x scf_bootstrap
rm -f deploy.zip
zip deploy.zip index.js package.json scf_bootstrap
```

Windows PowerShell：

```powershell
cd proxy\tcb-http
Compress-Archive index.js,package.json,scf_bootstrap deploy.zip
```

打包硬性要求（平台校验点）：

- zip **根目录就是这三个文件**，不要套一层外层文件夹；
- `scf_bootstrap` 为 **LF 换行**、可执行位 755（内容 `#!/bin/bash` + `node index.js`）；
- 校验：`unzip -l deploy.zip` 应见三文件在根，无目录前缀。

## 2. 登录控制台（本人）

- 用**桌面真实浏览器**打开腾讯云 CloudBase（云开发）控制台。
- 实测卡点：内置产品浏览器 sandbox 下，新版控制台「新建云函数」下拉事件挂不上、`#/scf/create` 被重定向回列表、刷新主体空白；旧版登录态未同步。**不要在 sandbox 浏览器里新建函数。**

## 3. 新建 HTTP 云函数

1. 云函数 → 新建 → 类型选 **HTTP 云函数 / Web 函数**（不是事件函数；函数类型创建后不可与事件函数互转）。
2. 名称另起，如 `classCloudHttp`；运行时 **Node.js 18.x**。
3. 上传方式选本地上传 zip，选第 1 步打好的 `deploy.zip`。
4. 启动由 `scf_bootstrap` 提供（`node index.js`），服务监听平台固定的 `0.0.0.0:9000`，控制台无需另填启动命令。

## 4. 配环境变量

函数配置 → 环境变量，按下表填写；Key 从旧 `proxy` 函数环境变量逐项抄，明文不进仓库、不写进页面源码。

| 变量名 | 用途 | 可否先空 |
| --- | --- | --- |
| `SF_KEY` | 硅基流动，优先兜底 | 可先只配这一家上线 |
| `SF_KEY_FALLBACK` | 硅基流动第二把兜底 Key（可选，`SF_KEY` 不可用时备用） | 可空 |
| `BL_KEY` | 阿里百炼 qwen3.8-flash（原 qwen-flash 2027-03-01 下线，已迁移） | 可空 |
| `QF_KEY` | 百度千帆 ernie-5.5-flash-preview | 可空 |
| `MS_KEY` | 魔搭 ModelScope Qwen3.5-27B | 可空 |
| `AI_KEY` | 智谱 GLM glm-4-flash | 可空 |
| `AI_POOL` | 可选，JSON 数组整体覆盖默认池 | 可空 |
| `AI_BASE` / `AI_MODEL` | 可选，老部署兼容分支 | 可空 |

`AI_POOL` 一旦存在即整体覆盖默认池；只配 `SF_KEY` 单家即可先跑通兜底。

**授权后用 CLI 核对旧函数现有 Key（路线 B/C 登录态下）**：

```bash
tcb fn list -e class-cloud-d0gpmd6vg58eab7aa          # 找旧事件函数名（线上 /proxy）
tcb fn detail <旧函数名> --json                        # 看现有配置与环境变量
tcb config pull fn <旧函数名> -o /tmp/old-fn.json       # 拉旧配置到本地对照
```

> 环境变量在 `detail/pull` 里是否明文返回取决于平台（可能脱敏）；拿不到明文的，回控制台旧函数环境变量页逐项抄到新函数。本机不存任何 Key 明文。

## 5. 挂 HTTP 访问路径、拿地址

- HTTP 访问服务 / 触发器给新函数配挂载路径，如 `/proxy2`。
- 拿到完整根地址，形如 `https://<env>-<id>.ap-shanghai.app.tcloudbase.com/proxy2`。
- 函数内只认 `/pool`、`/chat` 两条路由，平台会剥掉挂载前缀。

## 5b. 路线 B：CloudBase CLI 声明式部署（可选，替代第 2–5 步手动点控制台）

函数形态、运行时、网关路径、匿名访问已固化在同目录 `cloudbaserc.json`（函数名 `classCloudHttp`、`type: HTTP`、Node 18.15、超时 60s、内存 256MB、`public: true`、`gatewayPath: /proxy2`、无第三方依赖）。经 CLI 3.9.5 源码核实：`type / gatewayPath / public` 三项均由配置文件读取，命令行 `--httpFn --path /proxy2` 为冗余兜底；首次部署即由 CLI 创建函数并配好访问。

1. 本机装 Node 18+，全局安装 CLI：`npm i -g @cloudbase/cli`。
2. 登录（二选一，均本人操作，凭据不入仓库）：
   - **设备码授权（免提供密钥明文）**：`tcb login --flow device`，CLI 输出授权链接与用户码，在自己浏览器打开链接、登录腾讯云并同意即可，CLI 后台轮询拿令牌。
   - **API 密钥**：在 **访问管理 → API 密钥管理** 取 `SecretId` / `SecretKey`，再 `tcb login --apiKeyId <SecretId> --apiKey <SecretKey>`。
4. 进入函数目录部署：

```bash
cd proxy/tcb-http
tcb fn deploy classCloudHttp --httpFn --path /proxy2 --force --yes -e class-cloud-d0gpmd6vg58eab7aa
```

> `--httpFn` 显式声明 HTTP 函数（不带则默认建成事件函数、无法走 HTTP 地址，且类型创建后不可互转）；`--path /proxy2` 自动收敛网关路由；`--force --yes` 覆盖同名函数并跳过交互确认。
>
> **2026-12-01 CLI 实测已部署**：函数 `classCloudHttp`，网关 `/proxy2`，根地址 `https://class-cloud-d0gpmd6vg58eab7aa.service.tcloudbase.com/proxy2`；`/pool` 五家 usable、`/chat` SSE 分块 + `done:true`、本站 Origin 200、非本站 403、OPTIONS 204 均通过。
>
> **环境变量下发注意（CLI 3.9.5）**：`tcb config update fn <名>` 会弹交互选 Override / Merge（非 TTY 下 `echo ""` 回车取默认 Override）。五家纯 Key（SF/BL/QF/MS/AI）可正常下发；`AI_POOL` 的值是 JSON 数组字符串，会被 CLI 二次解析成数组对象，后端报 `Environment.Variables.*.Value ... should be string`。本次因此**不下发 `AI_POOL`**，函数走代码内置默认池（`index.js` 58–62 行，与旧池五家 base/model 等价）；后续若要在 CLI 侧覆盖池定义，需另找字符串透传方式或回控制台手工配。
>
> CLI 3.9.5 配置口径（已对照官方 schema 与本机 CLI 源码核实）：`type / gatewayPath / public / installDependency / memorySize / timeout / runtime / dir` 字段均合法；`timeout / memorySize` 无命令行 flag，只取 `cloudbaserc.json`；`runtime` 仅首次部署生效；配置文件缺 `envVariables` 字段时，部署后须回控制台核对六组 Key 未被清空（见第 8 节）。

5. 部署完成拿到根地址（同第 5 步，`/proxy2`）；环境变量仍按第 4 步在控制台配六组 Key。

> 口径：模型 Key 不写进 `cloudbaserc.json`、不进 GitHub Secrets。CLI 2.12.0 以下版本部署会**覆盖**线上环境变量，旧版需先把六组 Key 同步进配置；稳妥做法是 Key 留在控制台，CI 只更新代码。

### 路线 C：GitHub Actions 自动部署（骨架已前置）

仓库 `.github/workflows/deploy-http-fn.yml` 已备好流水线：函数代码变动推到 `main` 时，Runner 装 CloudBase CLI → 登录 → `tcb fn deploy classCloudHttp`，配置取自 `cloudbaserc.json`。

1. 仓库 **Settings → Secrets and variables → Actions** 建三个 Secret：
   - `TCB_SECRET_ID`：腾讯云 SecretId
   - `TCB_SECRET_KEY`：腾讯云 SecretKey
   - `TCB_ENV_ID`：环境 ID（可留空，取 `cloudbaserc.json` 内置的 `class-cloud-d0gpmd6vg58eab7aa`）
2. Secret 未填时，部署步骤自动判空跳过，不产生失败记录；填好后下次 push 即自动部署。
3. 模型 Key 仍在云函数控制台环境变量配，不进 Secret；首次部署创建函数后，按第 4 步补六组变量。

> 流水线骨架未经 Runner 实跑（沙箱无凭据、npm 镜像不通）；首次触发若有命令/参数差异，看 Actions 日志对照 `tcb fn deploy` 文档微调。

## 6. 地址填回主站（改两行常量，推送）

文件 `index.html`：

| 常量 | 位置 | 填值 |
| --- | --- | --- |
| `AI_BACKEND_STREAM` | 搜 `AI_BACKEND_STREAM = ""`（聊天 SSE，旧 `AI_BACKEND` 旁） | `<根地址>/chat` |
| `BACKEND_STREAM` | 设置框 IIFE 内，搜 `BACKEND_STREAM = ""`（池状态/用量，旧 `BACKEND` 旁） | `<根地址>`（**不含** `/pool`） |

- 两个常量留空时，仍走旧事件函数 `/proxy` 整段兜底，线上行为不变；旧函数不删。
- 改完提交推送，等 GitHub Pages 发布后强刷（清站点缓存）再验证。

## 7. 验收检查点

1. 池状态：浏览器/控制台请求 `<根地址>/pool`，返回 `{ "pool": […], "today": 今日本来源已用次数, "limit": 40 }`，不暴露 key。
2. 流式对话：POST `<根地址>/chat`，body `{"messages":[{"role":"user","content":"你好"}]}`，响应 `content-type: text/event-stream`，`data:` 分块陆续到达，末尾 `{"done":true}`。
3. 主站设置框额度区出现「今日已用 n/40 次」；提问逐字流出。
4. `/chat` 非本站 Origin 回 403；OPTIONS 预检回 204。`/pool` 为只读自查（不暴露 key），与旧函数一致不做 Origin 403：非本站也回 200，但 CORS 头不放行，浏览器跨域读不到；curl 直读属预期。

## 8. 回退与排障

- **流式有问题**：把第 6 步两个常量清空，即回到旧事件函数整段链路，旧函数保留兜底。
- **函数起不来**：查 `scf_bootstrap` 是否 LF + 可执行、zip 是否根目录三文件、运行时是否 Node 18.x。
- **403（仅 `/chat`）**：Origin 不在放行名单。放行仅 `https://medianigray.github.io`、`127.0.0.1:8766`、`localhost:8766`。`/pool` 只读不做 Origin 403（见验收点 4）。
- **500「没配任何模型 key」**：环境变量未生效或 Key 为空。若用 CLI / Actions 部署过，先回控制台核对六组 Key 是否还在——旧版 CLI（<2.12.0）部署会全量覆盖线上环境变量，配置文件里又不含 Key，可能被清空；重新补上即可。
- **长回答中途断流**：函数超时默认 60s（`cloudbaserc.json` 的 `timeout`，范围 1–900s）；模型响应慢被截断时调大该值重新部署。
- **用量不显示**：确认 `BACKEND_STREAM` 已指向新函数根路径；旧事件函数不回 `today/limit` 字段，前端判空后保留占位文案。

## 9. 不在本包范围

- 在线台账 / 共享 / 归档写回：等云数据库集合开好、函数可重新部署后再写后端。
- 扩展上架：开发者账号、实名、付款、正式视觉与商店截图由本人侧办理。
