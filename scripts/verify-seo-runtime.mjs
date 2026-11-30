import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

function read(file) {
  return fs.readFileSync(new URL('../' + file, import.meta.url), 'utf8');
}

function inlineScript(file) {
  return read(file).match(/<script>([\s\S]*?)<\/script>/)[1];
}

for (const [query, expected] of [
  ['?id=612', '/activities/612.html'],
  ['?id=759', '/activities/759.html'],
  ['', '/activities/'],
  ['?id=0', '/activities/'],
  ['?id=123abc', '/activities/'],
]) {
  const canonical = {};
  let target;
  vm.runInNewContext(inlineScript('detail.html'), {
    URLSearchParams,
    location: { search: query, replace: value => { target = value; } },
    document: { createElement: () => canonical, head: { append: () => {} } },
  });
  assert.equal(target, expected);
  assert.equal(canonical.href, 'https://bank.vooqqqm.com' + expected);
  assert.equal(canonical.rel, 'canonical');
}

let fallback;
vm.runInNewContext(inlineScript('404.html'), {
  location: { pathname: '/activities/99999.html', replace: value => { fallback = value; } },
});
assert.equal(fallback, '/activity-view.html?id=99999');

const source = read('assets/app.js');
const context = {
  window: { location: { search: '?q=电费&bank=中国农业银行&region=广东省&channel=微信', hash: '' } },
  URLSearchParams,
};
vm.runInNewContext(read('assets/china-regions.js'), context);
const filters = source.slice(source.indexOf('  const params = new URLSearchParams(window.location.search);'),
  source.indexOf("  const view = params.get('view')"));
vm.runInNewContext(source.slice(0, source.indexOf('const els =')) + '\n' +
  source.slice(source.indexOf('function matchesKeyword'), source.indexOf('function matchesView')) + '\n' +
  source.slice(source.indexOf('function matchesLinkFilters'), source.indexOf('function matchesAll')) + '\n' +
  filters + '\nthis.match = item => matchesLinkFilters(item) && matchesKeyword(item);', context);
const valid = {
  title: '电费立减', bankName: '农业银行', bankSub: '农行',
  region: '广东省', regionText: '广东省', channel: '微信支付', payText: '微信支付',
};
assert(context.match(valid));
assert(context.match({ ...valid, regionText: '全国' }));
assert(!context.match({ ...valid, title: '餐饮立减' }));
assert(!context.match({ ...valid, bankName: '交通银行', bankSub: '交行' }));
assert(!context.match({ ...valid, regionText: '上海市' }));
assert(!context.match({ ...valid, payText: '支付宝' }));
