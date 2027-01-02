const VERSION = "railai-passenger-v7.0.1-r12";
const SHELL = [
  "/",
  "/manifest.webmanifest",
  ...[
    "tracker.css",
    "tracker.js",
    "client.js",
    "journey.js",
    "trip.js",
    "questions.js",
    "assistant.js",
    "assistant.css",
    "onboard.css",
    "onboard.js",
    "passenger.css",
    "passenger.js",
    "research.js",
    "research.css",
    "express.svg",
    "india.svg",
    "sample.json",
    "icon.svg",
    "192.png",
    "512.png",
  ].map((f) => "/tracker/" + f),
];
const LEAFLET = [
  "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js",
  "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css",
];
self.addEventListener("install", (event) =>
  event.waitUntil(
    (async () => {
      const cache = await caches.open(VERSION);
      await cache.addAll(SHELL);
      await self.skipWaiting();
    })(),
  ),
);
self.addEventListener("activate", (event) =>
  event.waitUntil(
    (async () => {
      for (const k of await caches.keys())
        if (k.startsWith("railai-passenger-") && k !== VERSION)
          await caches.delete(k);
      await self.clients.claim();
    })(),
  ),
);
self.addEventListener("fetch", (event) => {
  const r = event.request,
    u = new URL(r.url);
  if (
    r.method !== "GET" ||
    r.headers.has("authorization") ||
    u.search ||
    !(
      (u.origin === location.origin && SHELL.includes(u.pathname)) ||
      LEAFLET.includes(r.url)
    )
  )
    return;
  event.respondWith(
    (async () => {
      const cache = await caches.open(VERSION);
      try {
        const response = await fetch(r);
        if (response.ok) await cache.put(r, response.clone());
        return response;
      } catch {
        return (
          (await cache.match(r, { ignoreSearch: true })) || Response.error()
        );
      }
    })(),
  );
});
