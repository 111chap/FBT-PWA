/* Cache only the public shell. Authenticated responses and API data are never cached here. */
const SHELL_CACHE = 'fbt-shell-v22';
const ASSETS = ['/app/', '/static/app.css', '/static/family-theme.css', '/static/theme.js', '/static/fonts.css', '/static/fonts/dm-sans.ttf', '/static/app.js', '/static/bill-enhancements.js', '/static/bill-enhancements.css', '/static/security-privacy.js', '/static/corrections.js', '/static/corrections.css', '/static/correction-plan.js', '/static/profile.js', '/static/profile.css', '/static/review.js', '/static/review.css', '/static/record-filters.js', '/static/offline-store.js', '/static/icon.svg', '/static/icon-180.png', '/static/icon-192.png', '/static/icon-512.png', '/static/manifest.webmanifest'];
self.addEventListener('install', event => {
  event.waitUntil(caches.open(SHELL_CACHE).then(cache => cache.addAll(ASSETS)));
});
self.addEventListener('activate', event => {
  event.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(key => key.startsWith('fbt-shell-') && key !== SHELL_CACHE).map(key => caches.delete(key)))).then(() => self.clients.claim()));
});
// Bound navigation waits, including DNS stalls and HTTP error responses.
self.addEventListener('message',event=>{if(event.data?.type==='ACTIVATE_WHEN_READY')self.skipWaiting();});
self.addEventListener('fetch', event => {
  const url=new URL(event.request.url);
  if(event.request.method!=='GET'||url.origin!==self.location.origin)return;
  const launch=event.request.mode==='navigate'&&url.pathname==='/app/';
  if(!launch&&!ASSETS.includes(url.pathname))return;
  event.respondWith((async()=>{
    const cache=await caches.open(SHELL_CACHE);
    if(!launch){const cached=await cache.match(url.pathname);if(cached)return cached;return fetch(event.request);}
    // Serve a shell matching this worker's assets. Reachability is checked by
    // the app, not by blocking launch on a navigation/DNS request.
    const shell=await cache.match('/app/');if(shell)return shell;
    const controller=new AbortController();
    const timeout=setTimeout(()=>controller.abort(),4000);
    try{
      const response=await fetch(event.request,{signal:controller.signal});
      if(response.ok&&!response.redirected)return response;
      throw new Error('Launch unavailable');
    }catch(_){return await cache.match('/app/')||Response.error();}
    finally{clearTimeout(timeout);}
  })());
});
self.addEventListener('push', event => {
  let message = {title: 'Family Bill Tracker', body: 'A family payment needs a look.'};
  try { if (event.data) message = {...message, ...event.data.json()}; } catch (_) { /* Show a generic notification. */ }
  event.waitUntil(self.registration.showNotification(String(message.title), {body: String(message.body), icon: '/static/icon-192.png', tag: 'fbt-reminder', data: {url: '/app/'}}));
});
self.addEventListener('notificationclick', event => {
  event.notification.close();
  event.waitUntil(clients.matchAll({type: 'window'}).then(windows => {
    const app = windows.find(win => new URL(win.url).pathname === '/app/');
    return app ? app.focus() : clients.openWindow('/app/');
  }));
});
