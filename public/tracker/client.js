"use strict";
// Keep public archive summaries and short-lived directory results in memory only.
window.railClient = (() => {
  const cache = new Map();
  const pending = new Map();
  function readJSON(path, cancellation) {
    // Onboard dwell estimates and history request the same archive on a lookup.
    const shared =
      !cancellation && /^\/api\/v7\/(history|station)\?/.test(path);
    if (!shared) return request(path, cancellation);
    if (cache.has(path)) return Promise.resolve(cache.get(path));
    if (!pending.has(path)) {
      const job = request(path)
        .then((data) => {
          if (cache.size >= 6) cache.delete(cache.keys().next().value);
          cache.set(path, data);
          return data;
        })
        .finally(() => pending.delete(path));
      pending.set(path, job);
    }
    return pending.get(path);
  }
  async function request(path, cancellation) {
    const timeout = AbortSignal.timeout(23000);
    const signal =
      cancellation && AbortSignal.any
        ? AbortSignal.any([timeout, cancellation])
        : timeout;
    const r = await fetch(path, { signal });
    if (!r.ok) {
      const err = await r.json().catch(() => ({}));
      throw Error(
        typeof err.detail === "string"
          ? err.detail
          : "Check your search and connection.",
      );
    }
    return r.json();
  }
  const directory = new Map();
  async function findTrains(name, signal) {
    const hit = directory.get(name);
    if (hit && hit.until > Date.now()) return hit.matches;
    const res = await fetch("/api/v7/live/names", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name }),
      signal,
    });
    if (!res.ok) throw Error("Directory unavailable");
    const { matches } = await res.json();
    if (!Array.isArray(matches)) throw Error("Invalid train directory");
    if (directory.size >= 8) directory.delete(directory.keys().next().value);
    directory.set(name, { matches, until: Date.now() + 300000 });
    return matches;
  }
  const cachedHistory = (n) =>
    cache.get("/api/v7/history?train=" + encodeURIComponent(n));
  let loading;
  function loadMaps() {
    if (window.L) return Promise.resolve(true);
    if (loading) return loading;
    function asset(tag, file, integrity) {
      return new Promise((resolve) => {
        const e = document.createElement(tag);
        e.crossOrigin = "anonymous";
        e.integrity = integrity;
        const url = "https://unpkg.com/leaflet@1.9.4/dist/leaflet." + file;
        if (tag === "link") {
          e.rel = "stylesheet";
          e.href = url;
        } else e.src = url;
        e.onload = () => resolve(true);
        e.onerror = () => resolve(false);
        document.head.append(e);
      });
    }
    loading = Promise.all([
      asset(
        "link",
        "css",
        "sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=",
      ),
      asset(
        "script",
        "js",
        "sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=",
      ),
    ]).then((results) => results.every(Boolean) && !!window.L);
    return loading;
  }
  return Object.freeze({
    readJSON,
    loadMaps,
    findTrains,
    cachedHistory,
    clearDirectory: () => directory.clear(),
  });
})();
