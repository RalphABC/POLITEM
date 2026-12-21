// Service worker minimo (PWA): cachea solo recursos estaticos; las paginas con datos nunca se guardan.
const CACHE = "politem-estaticos-v1";
const ESTATICOS = ["/static/css/app.css", "/static/js/app.js", "/static/js/htmx.min.js", "/static/img/icon.svg"];
self.addEventListener("install", (e) => { e.waitUntil(caches.open(CACHE).then((c) => c.addAll(ESTATICOS)).then(() => self.skipWaiting())); });
self.addEventListener("activate", (e) => { e.waitUntil(self.clients.claim()); });
self.addEventListener("fetch", (e) => {
  const u = new URL(e.request.url);
  if (e.request.method === "GET" && u.pathname.startsWith("/static/")) {
    e.respondWith(caches.match(e.request).then((r) => r || fetch(e.request)));
  }
});
