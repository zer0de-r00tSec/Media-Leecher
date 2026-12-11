// Minimaler Service Worker: noetig, damit Browser die App installierbar machen. Kein Offline-Cache.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", () => {});
