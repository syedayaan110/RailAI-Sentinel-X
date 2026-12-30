"use strict";
// Only public, immutable archive summaries are cached. Never retain a location or live report.
window.railClient = (() => {
  const cache = new Map();
  async function readJSON(path, cancellation) {
    const archive = /^\/api\/v7\/(history|station)\?/.test(path);
    if (archive && cache.has(path)) return cache.get(path);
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
    const data = await r.json();
    if (archive && !cancellation?.aborted) {
      if (cache.size >= 6) cache.delete(cache.keys().next().value);
      cache.set(path, data);
    }
    return data;
  }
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
  return Object.freeze({ readJSON, loadMaps });
})();
