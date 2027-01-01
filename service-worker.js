const STATIC_CACHE = 'yangmao-assistant-static-v68';
const RUNTIME_CACHE = 'yangmao-assistant-runtime-v68';
const STATIC_ASSETS = [
  '/',
  '/index.html',
  '/assets/styles.css?v=20270101-cps1',
  '/assets/coupon-center.css?v=20270101-cps3',
  '/assets/theme.css?v=20270101-cps1',
  '/assets/radar.css?v=20270101-cps1',
  '/assets/monetization.css?v=20270101-cps2',
  '/assets/cps-catalog.js?v=20270101-cps1',
  '/assets/jutuike-partner.js?v=20270101-cps1',
  '/assets/app.js?v=20261231-perf1',
  '/assets/monetization.js?v=20270101-cps1',
  '/assets/site-topic-menu.css?v=2',
  '/assets/site-topic-menu.js?v=2',
  '/assets/logo-lijianjin.png',
  '/assets/wechat-contact-qr.jpg',
  '/assets/miniprogram-qr.jpg'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(STATIC_CACHE).then((cache) => cache.addAll(STATIC_ASSETS))
  );
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(
      keys
        .filter((key) => ![STATIC_CACHE, RUNTIME_CACHE].includes(key) && !key.startsWith('yangmao-weblist-swr-'))
        .map((key) => caches.delete(key))
    ))
  );
  self.clients.claim();
});

self.addEventListener('fetch', (event) => {
  const { request } = event;
  if (request.method !== 'GET') return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin || url.pathname.startsWith('/go/')) return;

  const isSwrDataFeed =
    url.pathname === '/activities/web-list-head.json' ||
    url.pathname === '/activities/web-list.json' ||
    url.pathname === '/activities/overseas-catalog.json';
  if (isSwrDataFeed) {
    event.respondWith(
      caches.open(RUNTIME_CACHE).then(async (cache) => {
        const cached = await cache.match(request);
        const networkPromise = fetch(request)
          .then((response) => {
            if (response.ok) cache.put(request, response.clone());
            return response;
          })
          .catch(() => cached || Response.error());
        return cached || networkPromise;
      })
    );
    return;
  }

  const isWebsiteOfferSource =
    url.pathname === '/config/monetization.json' ||
    url.pathname === '/assets/cps-routes.json' ||
    url.pathname === '/assets/cps-catalog.js' ||
    url.pathname === '/activities/feed.json' ||
    url.pathname === '/activities/topics/travel-card-offers.html' ||
    url.pathname === '/activities/topics/dining-vouchers.html';
  if (request.mode === 'navigate' || isWebsiteOfferSource) {
    event.respondWith(
      fetch(request, { cache: 'no-cache' })
        .then((response) => {
          if (response.ok) {
            const cloned = response.clone();
            caches.open(RUNTIME_CACHE).then((cache) => cache.put(request, cloned));
          }
          return response;
        })
        .catch(async () => {
          const cached = await caches.match(request);
          return cached || (request.mode === 'navigate' ? caches.match('/index.html') : Response.error());
        })
    );
    return;
  }

  event.respondWith(
    caches.match(request).then((cached) => {
      if (cached) return cached;

      return fetch(request).then((response) => {
        const cloned = response.clone();
        caches.open(RUNTIME_CACHE).then((cache) => cache.put(request, cloned));
        return response;
      });
    })
  );
});
