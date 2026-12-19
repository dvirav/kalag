/* מסדר — service worker בסיסי: פתיחה מהירה גם בקליטה חלשה.
   ניווט: רשת קודם (עד 3 שניות), אחרת המעטפת השמורה.
   /assets: מטמון קודם (הקבצים עם hash, לא משתנים).
   GET /api: רשת קודם (עד 5 שניות), אחרת התשובה האחרונה ששמורה במכשיר. */
const CACHE = "misdar-v1";
const SHELL = ["/", "/manifest.webmanifest", "/icon-192.png", "/apple-touch-icon.png"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

function timeout(ms) {
  return new Promise((_, rej) => setTimeout(() => rej(new Error("timeout")), ms));
}

async function networkFirst(req, ms, fallbackKey) {
  const cache = await caches.open(CACHE);
  const net = fetch(req).then((res) => {
    if (res.ok) cache.put(fallbackKey || req, res.clone());
    return res;
  });
  try {
    return await Promise.race([net, timeout(ms)]);
  } catch (err) {
    const hit = await cache.match(fallbackKey || req);
    if (hit) return hit;
    return net; // אין מטמון — מחכים לרשת בכל זאת
  }
}

async function cacheFirst(req) {
  const cache = await caches.open(CACHE);
  const hit = await cache.match(req);
  if (hit) return hit;
  const res = await fetch(req);
  if (res.ok || res.type === "opaque") cache.put(req, res.clone());
  return res;
}

self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin === location.origin) {
    if (req.mode === "navigate") return e.respondWith(networkFirst(req, 3000, "/"));
    if (url.pathname.startsWith("/assets/")) return e.respondWith(cacheFirst(req));
    if (url.pathname.startsWith("/api/")) {
      if (url.pathname === "/api/me" || url.pathname === "/api/health") return;
      return e.respondWith(networkFirst(req, 5000));
    }
    return e.respondWith(networkFirst(req, 3000));
  }
  if (url.hostname === "fonts.googleapis.com" || url.hostname === "fonts.gstatic.com") {
    return e.respondWith(cacheFirst(req));
  }
});
