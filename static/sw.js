/* Retire the old offline shell: never serve a cached dashboard or API. */
self.addEventListener('install', event => { event.waitUntil(self.skipWaiting()); });
self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    await Promise.all((await caches.keys()).filter(k => k.startsWith('dy-trades-')).map(k => caches.delete(k)));
    await self.clients.claim();
    await self.registration.unregister();
  })());
});
