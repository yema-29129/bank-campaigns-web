const HOST = 'bank.vooqqqm.com';
const CATALOG_URL = 'https://bank.vooqqqm.com/assets/cps-routes.json';
const SLUG = /^\/go\/([a-z0-9]+(?:-[a-z0-9]+)*)$/;
const HEADERS = {
  'Cache-Control': 'no-store',
  'Referrer-Policy': 'no-referrer',
  'X-Robots-Tag': 'noindex, nofollow',
};

export default {
  async fetch(request) {
    const url = new URL(request.url);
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
