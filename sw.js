/* Armor's service worker: shows alerts that arrive by push, opens Armor when one is tapped, and takes a message
   that was sent to Armor from the phone's Share menu. It does not cache or change any page. */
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

/* A message sent to Armor from the phone's Share menu (see share_target in manifest.webmanifest). The phone posts it to /share.
   It is answered here, on the phone: the text or the picture waits in the phone's own storage until the page opens, and the page
   deletes it as soon as it has read it. It is never put in an address. Only when this file is gone from the phone (the site's data
   was cleared and Armor not opened since) does the post reach the web host, which refuses it. */
self.addEventListener('fetch', (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'POST' || u.origin !== self.location.origin || u.pathname !== '/share') return;
  e.respondWith((async () => {
    try {
      const f = await e.request.formData();
      const text = [...new Set(['title', 'text', 'url'].map((k) => f.get(k)).filter((x) => typeof x === 'string' && x.trim()))].join('\n').slice(0, 4000);
      const pic = f.get('picture');
      await caches.delete('armor-shared');
      const c = await caches.open('armor-shared');
      await c.put('/shared/text', new Response(JSON.stringify({ text, at: Date.now() }), { headers: { 'content-type': 'application/json' } }));
      if (pic && typeof pic !== 'string' && pic.size && /^image\/(png|jpeg|webp)$/.test(pic.type)) await c.put('/shared/picture', new Response(pic, { headers: { 'content-type': pic.type } }));
    } catch (_) { /* the page opens empty, ready for a paste */ }
    return Response.redirect('/?shared=1#check-msg', 303);
  })());
});
