/* Minimal PWA shell cache. API responses are never cached. */
const CACHE = 'nexus-ai-v1';
self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(['/', '/manifest.webmanifest'])));
  self.skipWaiting();
});
self.addEventListener('fetch', (e) => {
  if (e.request.url.includes('/api/')) return; // always network for API
  e.respondWith(fetch(e.request).catch(() => caches.match(e.request)));
});
