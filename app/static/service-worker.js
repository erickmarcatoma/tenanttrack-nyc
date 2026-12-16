// Offline support.
// - Static files: served from cache, refreshed in the background.
// - Pages: network first. Recently viewed reports and letters are saved so they open offline.
// - With no connection and no saved copy, show the offline page.
const VERSION = "v8";
const STATIC_CACHE = `tenanttrack-static-${VERSION}`;
const PAGE_CACHE = `tenanttrack-pages-${VERSION}`;
const MAX_PAGES = 10;
const OFFLINE_PAGES = ["/offline?lang=en", "/offline?lang=es"];
const STATIC_FILES = [
  "/static/css/app.css",
  "/static/js/app.js",
  "/static/js/htmx.min.js",
  "/static/manifest.json",
  "/static/icons/icon.svg",
  "/static/img/skyline.svg",
  "/static/img/building.svg",
  "/static/icons/icon-192.png",
];

// Pages worth keeping for offline use: home, reports, and letters. Chat and alert pages need the
// network anyway. A letter with the tenant's name or apartment is never saved (see docs/privacy.md).
const SAVED_PAGE = /^\/(building\/[^/]+(\/letter)?)?$/;
const PRIVATE_PARAMS = ["name", "apartment", "landlord"];
const shouldSave = (url) =>
  SAVED_PAGE.test(url.pathname) && !PRIVATE_PARAMS.some((p) => url.searchParams.get(p));

self.addEventListener("install", (event) => {
  event.waitUntil(
    Promise.all([
      caches.open(STATIC_CACHE).then((cache) => cache.addAll(STATIC_FILES)),
      caches.open(PAGE_CACHE).then((cache) => cache.addAll(OFFLINE_PAGES)),
    ])
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  const keep = [STATIC_CACHE, PAGE_CACHE];
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => !keep.includes(k)).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  if (request.mode === "navigate") {
    event.respondWith(page(request, url));
  } else if (url.pathname.startsWith("/static/")) {
    event.respondWith(staticFile(event, request));
  }
});

async function staticFile(event, request) {
  const cache = await caches.open(STATIC_CACHE);
  const cached = await cache.match(request);
  const fresh = fetch(request).then((response) => {
    if (response.ok) cache.put(request, response.clone());
    return response;
  });
  if (cached) {
    event.waitUntil(fresh.catch(() => {}));
    return cached;
  }
  return fresh;
}

async function page(request, url) {
  const cache = await caches.open(PAGE_CACHE);
  try {
    const response = await fetch(request);
    if (response.ok && shouldSave(url)) {
      await cache.put(request, response.clone());
      await trim(cache);
    }
    return response;
  } catch (err) {
    const saved = await cache.match(request);
    if (saved) return markOffline(saved);
    const lang = url.searchParams.get("lang") === "es" ? "es" : "en";
    return (await cache.match(`/offline?lang=${lang}`)) || Response.error();
  }
}

// Keep only the most recently saved pages (the offline pages always stay).
async function trim(cache) {
  const keys = (await cache.keys()).filter((req) => new URL(req.url).pathname !== "/offline");
  // cache.put on an existing URL moves it to the end, so the oldest are first.
  await Promise.all(keys.slice(0, Math.max(0, keys.length - MAX_PAGES)).map((req) => cache.delete(req)));
}

// Tell the page it came from the cache, and when it was saved, so it can show the offline note.
async function markOffline(response) {
  const html = await response.text();
  const savedAt = response.headers.get("date") || "";
  const marked = html.replace(
    /<html\b/i,
    `<html data-offline="1" data-saved-at="${savedAt.replace(/[^\w ,:+-]/g, "")}"`
  );
  const headers = new Headers(response.headers);
  headers.delete("content-length");
  return new Response(marked, { status: response.status, statusText: response.statusText, headers });
}
