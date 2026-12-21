const RELEASE = "6b36d81079d1";
const CACHE_PREFIX = `bangla-practice:${self.registration.scope}:`;
const CACHE_NAME = CACHE_PREFIX + RELEASE;

const FILES = [
  "./index.html", "./styles.css", "./app.js", "./core.js", "./storage.js",
  "./manifest.webmanifest", "./assets/bangla-serif.ttf", "./assets/noto-license.txt",
  "./assets/icon-192.png", "./assets/icon-512.png",
  "./data/script.csv", "./data/words.csv", "./data/phrases.csv",
];
const assetURLs = new Set(FILES.map(path => new URL(path, self.registration.scope).href));

self.addEventListener("install", event => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME);
    await cache.addAll(FILES.map(path => new Request(path, {cache: "reload"})));
  })());
});

self.addEventListener("activate", event => {
  event.waitUntil((async () => {
    const names = await caches.keys();
    await Promise.all(names
      .filter(name => name.startsWith(CACHE_PREFIX) && name !== CACHE_NAME)
      .map(name => caches.delete(name)));
    await self.clients.claim();
  })());
});

self.addEventListener("fetch", event => {
  const request = event.request;
  if (request.method !== "GET") return;
  if (request.mode === "navigate" && request.url.startsWith(self.registration.scope)) {
    event.respondWith((async () => {
      const cache = await caches.open(CACHE_NAME);
      return await cache.match("./index.html") || fetch(request);
    })());
    return;
  }
  if (assetURLs.has(request.url)) {
    event.respondWith((async () => {
      const cache = await caches.open(CACHE_NAME);
      return await cache.match(request) || fetch(request);
    })());
  }
});
