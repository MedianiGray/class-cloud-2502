/* 班级云库 · 离线壳
   策略：网络优先（改了页面立刻生效），断网时回落到缓存里的上一版。
   只接管本站同源 GET 请求；WPS、CDN、二维码库等外部资源一概不碰。 */

const CACHE = "class-cloud-2502-v1";
const SHELL = ["./", "./index.html", "./manifest.json", "./icon-192.png", "./icon-512.png"];

self.addEventListener("install", function (e) {
  e.waitUntil(
    caches.open(CACHE)
      .then(function (c) { return c.addAll(SHELL); })
      .then(function () { return self.skipWaiting(); })
  );
});

self.addEventListener("activate", function (e) {
  e.waitUntil(
    caches.keys()
      .then(function (keys) {
        return Promise.all(keys.filter(function (k) { return k !== CACHE; })
          .map(function (k) { return caches.delete(k); }));
      })
      .then(function () { return self.clients.claim(); })
  );
});

self.addEventListener("fetch", function (e) {
  const req = e.request;
  if (req.method !== "GET") return;

  let url;
  try { url = new URL(req.url); } catch (err) { return; }
  if (url.origin !== location.origin) return;

  /* 大体积素材不进离线缓存：浏览器 HTTP 缓存会照常处理，交给 Cache API 反而让首次访问多写一遍盘。
     pet/ 下近 9 MB 桌宠视频；ai-lab/tts-assets/ 下本地神经音 WASM 运行时与音色（约 8.7 MB）。
     这些资源断网时本就难以完整离线，回退到系统音/在线加载即可，不必在 Cache API 再落一份 */
  if (url.pathname.indexOf("/pet/") !== -1) return;
  if (url.pathname.indexOf("/ai-lab/tts-assets/") !== -1) return;

  e.respondWith(
    fetch(req).then(function (res) {
      if (res && res.status === 200 && res.type === "basic") {
        const copy = res.clone();
        caches.open(CACHE).then(function (c) { c.put(req, copy); });
      }
      return res;
    }).catch(function () {
      return caches.match(req).then(function (hit) {
        return hit || caches.match("./index.html");
      });
    })
  );
});
