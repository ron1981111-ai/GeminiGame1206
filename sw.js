/* ============================================================================
 * Neon VR 3D 保齡球館 — Service Worker
 * 策略：
 *  1. 安裝時預先快取 App Shell（index / manifest / icons）與 CDN 函式庫
 *  2. 頁面導航：Network First（4 秒逾時）→ 失敗改用快取，確保離線可開啟
 *  3. 同源靜態資源：Stale-While-Revalidate
 *  4. 第三方 CDN：版本固定的函式庫 Cache First；Google Fonts CSS 用 SWR
 * 更新版本時，只要修改 VERSION 即可讓舊快取被清除。
 * ========================================================================== */
const VERSION = 'v1.0.0';
const SHELL_CACHE = `neon-bowling-shell-${VERSION}`;
const RUNTIME_CACHE = `neon-bowling-runtime-${VERSION}`;

const SHELL_ASSETS = [
  './',
  './index.html',
  './manifest.json',
  './icons/favicon-32.png',
  './icons/apple-touch-icon.png',
  './icons/icon-72.png',
  './icons/icon-96.png',
  './icons/icon-128.png',
  './icons/icon-144.png',
  './icons/icon-152.png',
  './icons/icon-192.png',
  './icons/icon-384.png',
  './icons/icon-512.png',
  './icons/maskable-192.png',
  './icons/maskable-512.png'
];

// index.html 使用到的第三方資源（網址需與 index.html 完全一致）
const CDN_ASSETS = [
  'https://cdn.tailwindcss.com/3.4.17',
  'https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js',
  'https://cdnjs.cloudflare.com/ajax/libs/cannon.js/0.6.2/cannon.min.js',
  'https://cdnjs.cloudflare.com/ajax/libs/tone/14.8.49/Tone.js',
  'https://fonts.googleapis.com/css2?family=Noto+Sans+TC:wght@400;700;900&family=Orbitron:wght@600;900&display=swap'
];

const NAV_TIMEOUT_MS = 4000;

/* ---------- 安裝：預先快取 ---------- */
self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    const shell = await caches.open(SHELL_CACHE);
    await shell.addAll(SHELL_ASSETS);

    const runtime = await caches.open(RUNTIME_CACHE);
    await Promise.all(CDN_ASSETS.map(async (url) => {
      try {
        let res;
        try { res = await fetch(url); if (!res.ok) throw new Error(res.status); }
        catch (_) { res = await fetch(new Request(url, { mode: 'no-cors' })); }
        await runtime.put(url, res);
      } catch (err) {
        // 單一 CDN 失敗不影響安裝，之後會於執行期補快取
        console.warn('[SW] 預快取失敗:', url, err);
      }
    }));
  })());
});

/* ---------- 啟用：清除舊版快取 ---------- */
self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const keep = [SHELL_CACHE, RUNTIME_CACHE];
    const names = await caches.keys();
    await Promise.all(
      names.filter((n) => n.startsWith('neon-bowling-') && !keep.includes(n))
           .map((n) => caches.delete(n))
    );
    await self.clients.claim();
  })());
});

/* ---------- 頁面可通知 SW 立即套用更新 ---------- */
self.addEventListener('message', (event) => {
  if (event.data && event.data.type === 'SKIP_WAITING') self.skipWaiting();
});

/* ---------- 抓取策略 ---------- */
self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;

  const url = new URL(req.url);
  if (url.protocol !== 'http:' && url.protocol !== 'https:') return;

  if (req.mode === 'navigate') {
    event.respondWith(handleNavigation(req));
    return;
  }

  if (url.origin === self.location.origin) {
    event.respondWith(staleWhileRevalidate(req, SHELL_CACHE));
    return;
  }

  if (url.hostname === 'fonts.googleapis.com') {
    event.respondWith(staleWhileRevalidate(req, RUNTIME_CACHE));
    return;
  }

  event.respondWith(cacheFirst(req, RUNTIME_CACHE));
});

function cacheable(res) {
  return res && (res.ok || res.type === 'opaque');
}

async function handleNavigation(req) {
  const cache = await caches.open(SHELL_CACHE);
  try {
    const res = await Promise.race([
      fetch(req),
      new Promise((_, reject) => setTimeout(() => reject(new Error('timeout')), NAV_TIMEOUT_MS))
    ]);
    if (res && res.ok) cache.put('./index.html', res.clone());
    return res;
  } catch (_) {
    return (await cache.match('./index.html')) ||
           (await cache.match('./')) ||
           (await cache.match(req, { ignoreSearch: true })) ||
           new Response('目前離線，且尚未快取遊戲內容。', {
             status: 503,
             headers: { 'Content-Type': 'text/plain; charset=utf-8' }
           });
  }
}

async function staleWhileRevalidate(req, cacheName) {
  const cache = await caches.open(cacheName);
  const cached = await cache.match(req);
  const network = fetch(req).then((res) => {
    if (cacheable(res)) cache.put(req, res.clone());
    return res;
  }).catch(() => null);
  return cached || (await network) || Response.error();
}

async function cacheFirst(req, cacheName) {
  const cache = await caches.open(cacheName);
  const cached = await cache.match(req);
  if (cached) return cached;
  try {
    const res = await fetch(req);
    if (cacheable(res)) cache.put(req, res.clone());
    return res;
  } catch (err) {
    return Response.error();
  }
}
