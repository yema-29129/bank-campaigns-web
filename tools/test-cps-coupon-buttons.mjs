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

const routes = JSON.parse(await text('../assets/cps-routes.json')).routes;
const assertValidOffers = (entry, mustInclude) => {
  const list = ids(entry);
  assert.ok(list.length >= 3 && list.length <= 6, `Expected 3..6 offers for ${entry.title}, got ${list.length}`);
  for (const oid of list) {
    assert.ok(routes[oid] && routes[oid].url.startsWith('https://'), `Missing route for ${oid}`);
  }
  if (mustInclude) {
    assert.ok(list.includes(mustInclude), `Expected ${mustInclude} in ${list.join(',')} for ${entry.title}`);
  }
};

assert.equal(ids({ title: '滴滴打车支付优惠', region: '全国' })[0], 'didi-ride');
assertValidOffers({ title: '滴滴打车支付优惠', region: '全国' }, 'didi-ride');
assertValidOffers({ title: '香港滴滴打车与香港海洋公园门票', region: '香港' }, 'ctrip-hk-ocean-park');
assertValidOffers({ title: '澳门金沙·满3000减至高680元', region: '中国澳门', channel: '支付宝' }, 'ctrip-macau-hotel');
assertValidOffers({ title: '银联卡·日本扫码最高减10%', region: '日本', channel: '云闪付' }, 'klook-japan-jr-pass');
assertValidOffers({ title: '香港往返澳门金光飞航刷卡优惠', region: '香港', channel: 'Mastercard' }, 'klook-hk-macau-ferry');
assertValidOffers({ title: '外卡绑微信支付入境中国消费满减', region: '境外', audienceScope: 'international' }, 'klook-china-inbound-esim');
assertValidOffers({ title: '新加坡圣淘沙万事达返现', region: '新加坡', channel: 'Mastercard' }, 'klook-singapore-uss-gardens');
assertValidOffers({ title: '柳州银行社保卡·桂林公交减1.99元', region: '广西桂林', channel: '云闪付' }, 'didi-ride');
assertValidOffers({ title: '冬游四川·11万张门票0元抢', region: '四川省', channel: '美团,飞猪' }, 'fliggy-scenic-tickets');
assertValidOffers({ title: '泉州数码·满6000享10%补贴', region: '福建省泉州市', channel: '云闪付' }, 'jd-mall-subsidy');
assertValidOffers({ title: '工行信用卡·星巴克瑞幸满30减10', region: '全国', channel: '微信支付' }, 'meituan-drinks-cafe');
assert.ok(ids({ title: '某行活动', relatedCoupons: ['meituan_waimai'] })[0] === 'meituan-delivery');
assert.deepEqual(ids({ title: '滴滴打车、京东外卖、饿了么', status: 'ended' }), []);
assertValidOffers({ title: '滴滴打车、京东外卖、饿了么' }, 'didi-ride');
assert.deepEqual(ids({ title: '顺手领立减金', category: '通用立减金' }), ['jutuike-meituan-hidden', 'jutuike-taobao-flash', 'jutuike-mall', 'jutuike-hotel-hub']);
assert.equal(ids({ title: '周末酒店住宿订房优惠' })[0], 'jutuike-hotel-hub');
assert.deepEqual(ids({ title: '淘宝闪购商超日用品立减' }).slice(0, 3), ['jutuike-taobao-flash', 'jutuike-meituan-hidden', 'jutuike-mall']);
assert.deepEqual(ids({ title: '咖啡奶茶到店立减' }).slice(0, 2), ['jutuike-meituan-hidden', 'jutuike-meituan-picks']);
for (const [id, url, backup] of [
  ['jutuike-meituan-hidden', 'https://kurl05.cn/th6k1a', 'https://s.t28.cn/al8ltyWq'],
  ['jutuike-taobao-flash', 'https://kurl05.cn/th6dnL', 'https://s.t28.cn/eDes0VBW'],
  ['jutuike-mall', 'https://kurl04.cn/t9MRzi', 'https://s.t28.cn/dg1E0s0h'],
  ['jutuike-hotel-hub', 'https://kurl04.cn/thzEFe', 'https://s.t28.cn/3G5RcQ5A'],
  ['jutuike-meituan-picks', 'https://kurl04.cn/t9MgDg', 'https://s.t28.cn/xiWyGOz7']
]) {
  assert.equal(routes[id].url, url);
  assert.equal(routes[id].backup_url, backup);
  assert.match(partner.render({ title: id === 'jutuike-meituan-picks' ? '咖啡奶茶到店立减' : '顺手领立减金' }), new RegExp(`/go/${id}\\?backup=1`));
}
assert.match(partner.renderRuleCouponButtons('关联领券：美团(meituan_waimai)', {}), /\/go\/meituan-delivery/);

const center = await text('../coupons.html');
const robotGroups = (await text('../robots.txt')).split(/\n\n+/).filter(group => group.startsWith('User-agent:'));
assert.ok(robotGroups.length > 0 && robotGroups.every(group => group.includes('Disallow: /go/')));
assert.match(center, /rel="canonical" href="https:\/\/bank\.vooqqqm\.com\/coupons\.html"/);
const featured = [...center.matchAll(/<section class="coupon-section" id="([^"]+)">(.*?)<\/section>/gs)]
  .map(([, category, html]) => [category, (html.match(/class="coupon-card"/g) || []).length]);
assert.deepEqual(featured.map(([category]) => category), ['food', 'rides', 'hotels', 'flights', 'outbound', 'life']);
assert.ok(featured.every(([, count]) => count >= 3 && count <= 60));
for (const [anchor, href] of center.matchAll(/<a\b[^>]*href="([^"]+)"[^>]*>/g)) {
  assert.ok(href.startsWith('/') || href.startsWith('#'), href);
  if (href.startsWith('/go/')) {
    assert.match(anchor, /rel="sponsored (?:nofollow )?noopener noreferrer"/);
    assert.ok(routes[href.slice(4).split('?')[0]]);
  }
}

const originalFetch = globalThis.fetch;
try {
  globalThis.fetch = async url => {
    assert.equal(url, 'https://bank.vooqqqm.com/assets/cps-routes.json');
    return Response.json({ routes: {
      valid: { url: 'https://merchant.example/promo?affiliate=yangmaozhushou', backup_url: 'https://backup.example/promo', expires: '2099-01-01' },
      old: { url: 'https://merchant.example/old', expires: '2000-01-01' },
      insecure: { url: 'http://merchant.example/offer', expires: '2099-01-01' }
    } });
  };
  const call = (path, method = 'GET') => edge.fetch(new Request('https://bank.vooqqqm.com' + path, { method }));
  const result = await call('/go/valid?url=https://invalid.example');
  assert.equal(result.status, 302);
  assert.equal(result.headers.get('Location'), 'https://merchant.example/promo?affiliate=yangmaozhushou');
  assert.equal((await call('/go/valid?backup=1')).headers.get('Location'), 'https://backup.example/promo');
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
