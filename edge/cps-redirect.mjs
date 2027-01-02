const HOST = 'bank.vooqqqm.com';
const CATALOG_URL = 'https://bank.vooqqqm.com/assets/cps-routes.json';
const SEO_ROUTES_URL = 'https://bank.vooqqqm.com/assets/seo-redirects.json';
const SLUG = /^\/go\/([a-z0-9]+(?:-[a-z0-9]+)*)$/;
const HEADERS = {
  'Cache-Control': 'no-store',
  'Referrer-Policy': 'no-referrer',
  'X-Robots-Tag': 'noindex, nofollow',
};

export default {
  async fetch(request) {
    const url = new URL(request.url);
    if (url.hostname === HOST && /^\/activities\/[1-9][0-9]*\.html$/.test(url.pathname)) {
      if (!['GET', 'HEAD'].includes(request.method)) return new Response('Method not allowed', { status: 405 });
      try {
        const upstream = await fetch(SEO_ROUTES_URL, { redirect: 'error' });
        if (!upstream.ok) return fetch(request);
        const { routes } = await upstream.json();
        const rule = Object.hasOwn(routes, url.pathname) ? routes[url.pathname] : null;
        if (!rule) return fetch(request);
        if (rule.status === 301 && /^\/activities\/[1-9][0-9]*\.html$/.test(rule.location)) {
          return new Response(null, { status: 301, headers: { Location: new URL(rule.location, url.origin).href, 'Cache-Control': 'public, max-age=3600' } });
        }
        return new Response('Gone', { status: 410, headers: { 'X-Robots-Tag': 'noindex', 'Cache-Control': 'public, max-age=3600' } });
      } catch { return fetch(request); }
    }
    const match = url.pathname.match(SLUG);
    if (url.hostname !== HOST || !match || match[1].length > 80) {
      return new Response('Not found', { status: 404, headers: HEADERS });
    }
    if (!['GET', 'HEAD'].includes(request.method)) {
      return new Response('Method not allowed', {
        status: 405, headers: { ...HEADERS, Allow: 'GET, HEAD' },
      });
    }

    try {
      const upstream = await fetch(CATALOG_URL, { redirect: 'error' });
      if (!upstream.ok) return unavailable();
      const { routes } = await upstream.json();
      const slug = match[1];
      const offer = routes && Object.hasOwn(routes, slug) ? routes[slug] : null;
      const today = new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Shanghai' }).format(new Date());
      if (!offer || (offer.expires && offer.expires < today)) {
        return new Response('Offer unavailable', { status: 404, headers: HEADERS });
      }

      const useBackup = url.searchParams.get('backup') === '1' && Boolean(offer.backup_url);
      const destination = new URL(useBackup ? offer.backup_url : offer.url);
      if (destination.protocol !== 'https:' || destination.username || destination.password ||
          destination.port || destination.hostname === HOST) return unavailable();
      return new Response(null, {
        status: 302, headers: { ...HEADERS, Location: destination.href },
      });
    } catch {
      return unavailable();
    }
  },
};

function unavailable() {
  return new Response('Offer service unavailable', { status: 503, headers: HEADERS });
}
