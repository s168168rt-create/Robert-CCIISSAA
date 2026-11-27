/* ============================================================
   CISA 備考系統 — Service Worker
   策略：
     - 預先快取（install）整個 App Shell 與離線題庫
     - 導覽請求：Network First → 失敗回落快取的 index.html（離線可用）
     - 同源靜態資源：Cache First（題庫大、不常變動）
     - 第三方（YouTube 等）：不攔截，交給瀏覽器
   ============================================================ */
const VERSION = 'cisa-v1.0.0';
const CACHE = VERSION;

const PRECACHE = [
  './',
  './index.html',
  './manifest.json',
  './data/zhs.js',
  './data/syllabus.js',
  './data/gloss.js',
  './data/start.js',
  './data/genai.js',
  './data/bank.js',
  './icons/icon-72.png',
  './icons/icon-96.png',
  './icons/icon-128.png',
  './icons/icon-144.png',
  './icons/icon-152.png',
  './icons/icon-192.png',
  './icons/icon-256.png',
  './icons/icon-384.png',
  './icons/icon-512.png',
  './icons/maskable-192.png',
  './icons/maskable-512.png',
  './icons/apple-touch-icon.png',
  './icons/favicon-16.png',
  './icons/favicon-32.png',
  './icons/shortcut-drill.png',
  './icons/shortcut-exam.png',
  './icons/shortcut-map.png'
];

self.addEventListener('install', (e) => {
  e.waitUntil((async () => {
    const c = await caches.open(CACHE);
    // 逐一加入，單一檔案失敗不中斷整體安裝
    await Promise.all(PRECACHE.map(async (u) => {
      try { await c.add(new Request(u, { cache: 'reload' })); }
      catch (err) { console.warn('[sw] precache miss:', u); }
    }));
    self.skipWaiting();
  })());
});

self.addEventListener('activate', (e) => {
  e.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k)));
    if (self.registration.navigationPreload) {
      try { await self.registration.navigationPreload.enable(); } catch (err) {}
    }
    await self.clients.claim();
  })());
});

self.addEventListener('message', (e) => {
  if (e.data === 'skipWaiting') self.skipWaiting();
  if (e.data === 'version') e.source && e.source.postMessage({ version: VERSION });
});

self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET') return;

  const url = new URL(req.url);
  // 只處理同源資源；外部連結（YouTube、ISACA）直接放行
  if (url.origin !== self.location.origin) return;

  // 導覽：先網路（取得更新），離線時回落 index.html
  if (req.mode === 'navigate') {
    e.respondWith((async () => {
      try {
        const pre = await e.preloadResponse;
        if (pre) { putCache(req, pre.clone()); return pre; }
        const net = await fetch(req);
        putCache(req, net.clone());
        return net;
      } catch (err) {
        const c = await caches.open(CACHE);
        return (await c.match(req)) || (await c.match('./index.html')) || Response.error();
      }
    })());
    return;
  }

  // 靜態資源：快取優先，背景更新
  e.respondWith((async () => {
    const c = await caches.open(CACHE);
    const hit = await c.match(req, { ignoreSearch: true });
    if (hit) {
      e.waitUntil(fetch(req).then(r => { if (r && r.ok) c.put(req, r.clone()); }).catch(() => {}));
      return hit;
    }
    try {
      const net = await fetch(req);
      if (net && net.ok && net.type === 'basic') c.put(req, net.clone());
      return net;
    } catch (err) {
      return new Response('離線中且找不到此資源 / Offline and not cached', {
        status: 504, headers: { 'Content-Type': 'text/plain; charset=utf-8' }
      });
    }
  })());
});

function putCache(req, res) {
  if (!res || !res.ok) return;
  caches.open(CACHE).then(c => c.put(req, res)).catch(() => {});
}
