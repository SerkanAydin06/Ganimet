// Uygulamanın kabuğunu saklar: internetsiz de açılır. Fiyat dosyalarını veri.js kendisi saklar.
/*KABUK*/
self.addEventListener("install", e => e.waitUntil(caches.open(KABUK)
  .then(c => c.addAll(DOSYALAR.map(f => new Request(f, { cache: "reload" })))).then(() => self.skipWaiting())));
self.addEventListener("activate", e => e.waitUntil(caches.keys()
  .then(all => Promise.all(all.filter(k => k.startsWith("ganimet-") && k !== KABUK).map(k => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener("fetch", e => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin || /\.json$/.test(url.pathname)) return;
  e.respondWith(caches.open(KABUK).then(c => c.match(e.request.mode === "navigate" ? "./" : e.request, { ignoreSearch: true })).then(r => r || fetch(e.request)));
});
