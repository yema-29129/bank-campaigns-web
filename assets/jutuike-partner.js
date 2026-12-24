(function (global) {
  'use strict';

  const overseas = /香港|港澳|澳[门門]|台[湾灣]|境外|海外|出[境国]|国际航班|国际酒店|日本|韩国|泰国|新加坡|马来西亚|欧洲|美国|英国|澳洲|加拿大|Trip\.com|Klook|KKday/i;
  const generic = /^(?:(?:微(?:信|支)|支付[宝寶]|银联|云闪付)?(?:通用)?(?:立减金|支付红包|通用消费券))$/;
  const escapeHtml = value => String(value ?? '').replace(/[&<>"']/g, char => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[char]);

  function matchOffers(activity, today = new Intl.DateTimeFormat('sv-SE', {
    timeZone: 'Asia/Shanghai'
  }).format(new Date())) {
    if (!activity || ['ended', 'unavailable', 'upcoming'].includes(activity.status)) return [];
    const end = String(activity.validTo || activity.endDate || '').slice(0, 10);
    if (/^\d{4}-\d{2}-\d{2}$/.test(end) && end < today) return [];
    const available = (global.CPS_OFFERS || []).filter(offer => !offer.expires || offer.expires >= today);
    const title = activity.title || '';
    const region = `${activity.region || ''} ${title}`.replace(/美国运通/g, '');
    const scope = activity.audienceScope === 'international' ? 'international'
      : /香港|港澳/.test(region) ? 'hong-kong' : overseas.test(region) ? 'outbound' : 'domestic';
    const primary = [title, activity.consumeChannel, activity.channel].filter(Boolean).join(' ').toLowerCase();
    const body = [activity.desc, activity.pathDesc, activity.tags].filter(Boolean).join(' ').toLowerCase();
    const keys = new Set([
      activity.relatedCoupons,
      ...[activity.awardDesc || activity.award_desc, activity.pathDesc, activity.offer, activity.participation]
        .flatMap(value => Array.from(String(value || '').matchAll(/^\s*关联领券[：:]\s*(.+)$/gm), match => match[1])),
    ].join(' ').toLowerCase().match(/[a-z][a-z0-9_]+/g) || []);

    const matches = [];
    for (const offer of available) {
      if (offer.region_scope !== scope && !(scope === 'hong-kong' && offer.region_scope === 'outbound')) continue;
      const direct = offer.match_keywords.some(word => primary.includes(word.toLowerCase()));
      const explicit = offer.keys.some(key => keys.has(key));
      const contextual = offer.match_keywords.some(word => body.includes(word.toLowerCase()));
      if (direct || explicit || contextual) matches.push({ offer, direct, explicit });
    }
    matches.sort((a, b) => Number(b.explicit) - Number(a.explicit) || Number(b.direct) - Number(a.direct));
    if (matches.length) return matches.slice(0, 2).map(match => match.offer);
    const category = String(activity.category || activity.categoryName || '').trim();
    return scope === 'domestic' && generic.test(category)
      ? available.filter(offer => offer.generic_fallback).slice(0, 1)
      : [];
  }

  function isCouponRuleGroup(title, items) {
    return /关联领券/.test(String(title || '')) || (Array.isArray(items) && items.length > 0 &&
      items.every(item => /^\s*关联领券[：:]/.test(String(item || ''))));
  }

  function stripCouponBlock(text) {
    return String(text || '').replace(/(?:^|\n)\s*【关联领券跳转】[\s\S]*?(?=\n\s*【|$)/g, '')
      .replace(/^\s*关联领券[：:][^\n]*$/gm, '').replace(/\n{3,}/g, '\n\n').trim();
  }

  function render(activity) {
    const matches = matchOffers(activity);
    if (!matches.length) return '';
    const links = matches.map(offer => `<a class="detail-link" href="/go/${escapeHtml(offer.offer_id)}" target="_blank" rel="sponsored nofollow noopener">${escapeHtml(offer.title)}</a>`).join(' ');
    return `<aside class="jtk-partner-box" aria-label="相关领券"><strong>相关领券</strong> ${links} <a href="/coupons.html">查看领券中心</a><p class="seo-card-meta">部分链接含推广佣金。能否叠加银行优惠，以券规则和收银台为准。</p></aside>`;
  }

  const api = { isCouponRuleGroup, stripCouponBlock, renderRuleCouponButtons: () => '', matchOffers, render };
  global.JutuikePartner = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
