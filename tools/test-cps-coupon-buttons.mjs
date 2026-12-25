import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import vm from 'node:vm';
import edge from '../edge/cps-redirect.mjs';

const text = path => readFile(new URL(path, import.meta.url), 'utf8');
const browser = vm.createContext({ window: {} });
vm.runInContext(await text('../assets/cps-catalog.js'), browser);
vm.runInContext(await text('../assets/jutuike-partner.js'), browser);
const partner = browser.window.JutuikePartner;
const today = '2026-12-25';
const ids = entry => Array.from(partner.matchOffers(entry, today), offer => offer.offer_id);

assert.equal(ids({ title: '滴滴打车支付优惠', region: '全国' })[0], 'didi-ride');
assert.ok(ids({ title: '滴滴打车支付优惠', region: '全国' }).length >= 3 && ids({ title: '滴滴打车支付优惠', region: '全国' }).length <= 6);
assert.ok(ids({ title: '香港滴滴打车与香港海洋公园门票', region: '香港' }).includes('ctrip-hk-ocean-park'));
assert.ok(ids({ title: '香港滴滴打车与香港海洋公园门票', region: '香港' }).length >= 3 && ids({ title: '香港滴滴打车与香港海洋公园门票', region: '香港' }).length <= 6);
assert.ok(ids({ title: '澳门金沙·满3000减至高680元', region: '中国澳门', channel: '支付宝' }).length >= 3 && ids({ title: '澳门金沙·满3000减至高680元', region: '中国澳门', channel: '支付宝' }).length <= 6);
assert.ok(ids({ title: '某行活动', relatedCoupons: ['meituan_waimai'] })[0] === 'meituan-delivery');
assert.deepEqual(ids({ title: '滴滴打车、京东外卖、饿了么', status: 'ended' }), []);
assert.ok(ids({ title: '滴滴打车、京东外卖、饿了么' }).length >= 3 && ids({ title: '滴滴打车、京东外卖、饿了么' }).length <= 6);
assert.ok(ids({ title: '顺手领立减金', category: '通用立减金' }).length >= 3 && ids({ title: '顺手领立减金', category: '通用立减金' }).length <= 6);
assert.match(partner.renderRuleCouponButtons('关联领券：美团(meituan_waimai)', {}), /\/go\/meituan-delivery/);

const center = await text('../coupons.html');
const routes = JSON.parse(await text('../assets/cps-routes.json')).routes;
const robotGroups = (await text('../robots.txt')).split(/\n\n+/).filter(group => group.startsWith('User-agent:'));
assert.ok(robotGroups.length > 0 && robotGroups.every(group => group.includes('Disallow: /go/')));
assert.match(center, /rel="canonical" href="https:\/\/bank\.vooqqqm\.com\/coupons\.html"/);
const featured = [...center.matchAll(/<section class="coupon-section" id="([^"]+)">(.*?)<\/section>/gs)]
  .map(([, category, html]) => [category, (html.match(/class="coupon-card"/g) || []).length]);
assert.deepEqual(featured.map(([category]) => category), ['food', 'rides', 'hotels', 'flights', 'outbound', 'life']);
assert.ok(featured.every(([, count]) => count >= 3 && count <= 18));
for (const [anchor, href] of center.matchAll(/<a\b[^>]*href="([^"]+)"[^>]*>/g)) {
  assert.ok(href.startsWith('/') || href.startsWith('#'), href);
  if (href.startsWith('/go/')) {
    assert.match(anchor, /rel="sponsored nofollow noopener"/);
    assert.ok(routes[href.slice(4)]);
  }
}

const originalFetch = globalThis.fetch;
try {
  globalThis.fetch = async url => {
    assert.equal(url, 'https://bank.vooqqqm.com/assets/cps-routes.json');
    return Response.json({ routes: {
      valid: { url: 'https://merchant.example/promo?affiliate=yangmaozhushou', expires: '2099-01-01' },
      old: { url: 'https://merchant.example/old', expires: '2000-01-01' },
      insecure: { url: 'http://merchant.example/offer', expires: '2099-01-01' }
    } });
  };
  const call = (path, method = 'GET') => edge.fetch(new Request('https://bank.vooqqqm.com' + path, { method }));
  const result = await call('/go/valid?url=https://invalid.example');
  assert.equal(result.status, 302);
  assert.equal(result.headers.get('Location'), 'https://merchant.example/promo?affiliate=yangmaozhushou');
  assert.equal(result.headers.get('X-Robots-Tag'), 'noindex, nofollow');
  assert.equal(result.headers.get('Cache-Control'), 'no-store');
  assert.equal((await call('/go/valid', 'HEAD')).status, 302);
  assert.equal((await call('/go/valid', 'POST')).status, 405);
  assert.equal((await call('/go/unknown')).status, 404);
  assert.equal((await call('/go/old')).status, 404);
  assert.equal((await call('/go/insecure')).status, 503);
  assert.equal((await call('/go/valid/extra')).status, 404);
} finally {
  globalThis.fetch = originalFetch;
}

console.log(`Coupon checks passed: ${featured.map(([key, count]) => key + '=' + count).join(', ')}`);
