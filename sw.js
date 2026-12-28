/* Armor's service worker: shows alerts that arrive by push, and opens Armor when one is tapped.
   It does not cache or change any page. */
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (e) => e.waitUntil(self.clients.claim()));

self.addEventListener('push', (e) => {
  let d = {};
  try { d = e.data ? e.data.json() : {}; } catch (_) { d = { body: e.data ? e.data.text() : '' }; }
  const url = typeof d.url === 'string' && d.url.startsWith('/') && !d.url.startsWith('//') ? d.url : '/#console';
  e.waitUntil(self.registration.showNotification(String(d.title || 'Armor').slice(0, 80), {
    body: String(d.body || '').slice(0, 400),
    tag: String(d.tag || 'armor').slice(0, 64),
    renotify: true,
    lang: d.lang === 'en' ? 'en' : 'ar',
    dir: d.dir === 'ltr' ? 'ltr' : 'rtl',
    icon: '/assets/icon-192.png',
    badge: '/assets/badge-96.png',
    data: { url },
  }));
});

self.addEventListener('notificationclick', (e) => {
  e.notification.close();
  const target = new URL((e.notification.data && e.notification.data.url) || '/#console', self.location.origin).href;
  e.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((wins) => {
    for (const w of wins) {
      if (new URL(w.url).origin === self.location.origin) return w.navigate(target).then((x) => (x || w).focus()).catch(() => w.focus());
    }
    return self.clients.openWindow(target);
  }));
});

/* For one day in December 2026 Armor also stood in the phone's Share menu. On a phone that still shows it there, what is
   shared is dropped here, on the phone, and the home page opens. Nothing is kept or sent. */
self.addEventListener('fetch', (e) => {
  if (e.request.method === 'POST' && new URL(e.request.url).pathname === '/share') e.respondWith(Response.redirect('/', 303));
});
