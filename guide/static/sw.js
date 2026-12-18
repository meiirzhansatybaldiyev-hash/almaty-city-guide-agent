// Service worker: the app shell works offline (saved plans and shared links still open).
// Pages and code: network first, cache as fallback. Leaflet from unpkg: cache first.
// Map tiles are not cached by us (OSM tile policy), the browser's HTTP cache handles them.
// The API is never cached: every plan is made fresh by the agent.
const VERSION = "guide-v18";
const SHELL = ["/", "/static/app.css", "/static/app.js", "/static/icons/icon.svg",
               "/static/icons/icon-192.png", "/manifest.webmanifest"];

self.addEventListener("install", e => {
  e.waitUntil(caches.open(VERSION).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", e => {
  e.waitUntil(caches.keys()
    .then(keys => Promise.all(keys.filter(k => k !== VERSION).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener("fetch", e => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.pathname.startsWith("/api/")) return;
  const external = url.origin !== location.origin;
  if (external && !/unpkg\.com/.test(url.host)) return;
  e.respondWith(external ? cacheFirst(e.request) : networkFirst(e.request));
});

async function networkFirst(req) {
  const cache = await caches.open(VERSION);
  try {
    // revalidate, never an old HTTP-cached copy (a navigation Request cannot take options, so pass the URL)
    const res = await fetch(req.url, { cache: "no-cache", credentials: "same-origin" });
    if (res.ok) cache.put(req, res.clone());
    return res;
  } catch {
    return (await cache.match(req, { ignoreSearch: true })) || (await cache.match("/"));
  }
}

async function cacheFirst(req) {
  const cache = await caches.open(VERSION + "-ext");
  const hit = await cache.match(req);
  if (hit) return hit;
  const res = await fetch(req);
  if (res.ok || res.type === "opaque") cache.put(req, res.clone());
  return res;
}
