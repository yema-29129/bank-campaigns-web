(function (global) {
  'use strict';

  const overseas = /香港|港澳|澳[门門]|台[湾灣]|境外|海外|出[境国]|国际航班|国际酒店|日本|韩国|泰国|新加坡|马来西亚|欧洲|美国|英国|澳洲|澳大利亚|新西兰|加拿大|阿联酋|迪拜|Trip\.com|Agoda|Klook|KKday/i;
  const shoppingHint = /京东|拼多多|淘宝|天猫|网购|电商|购物|猫超|商超|超市/i;
  const AGGREGATE_IDS = ['jutuike-meituan-hidden', 'jutuike-taobao-flash', 'jutuike-mall', 'jutuike-hotel-hub', 'jutuike-meituan-picks'];
  const HOTEL_INTENT = /酒店|住宿|民宿|订房/;
  const FOOD_INTENT = /餐饮|外卖|美食|到店|咖啡|奶茶|茶饮|本地生活/;
  const SHOPPING_INTENT = /淘宝|天猫|闪购|商超|超市|便利店|日用品|即时零售|百货/;
  const REL = 'sponsored noopener noreferrer';
  const TICKET_SVG = '<svg class="jtk-coupon-ico" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 6.5A1.5 1.5 0 0 1 4.5 5h11A1.5 1.5 0 0 1 17 6.5v1.6a1.9 1.9 0 0 0 0 3.8v1.6a1.5 1.5 0 0 1-1.5 1.5h-11A1.5 1.5 0 0 1 3 13.5v-1.6a1.9 1.9 0 0 0 0-3.8V6.5Z"/><path d="M8.5 5.5v9" stroke-dasharray="2 2"/></svg>';

  const DOMESTIC_FALLBACK = [
    'meituan-delivery',
    'eleme-delivery',
    'jd-delivery',
    'didi-ride',
    'jd-mall-subsidy',
    'pdd-coupon-center',
    'meituan-tuangou',
    'fliggy-hotel'
  ];
  const FOOD_FALLBACK = [
    'meituan-delivery',
    'eleme-delivery',
    'jd-delivery',
    'meituan-tuangou',
    'meituan-drinks-cafe',
    'taobao-shangou'
  ];
  const SHOPPING_FALLBACK = [
    'jd-mall-subsidy',
    'pdd-coupon-center',
    'jd-miaosha',
    'meituan-shangou',
    'taobao-shangou',
    'meituan-delivery'
  ];
  const RIDES_FALLBACK = [
    'didi-ride',
    't3-ride',
    'huaxiaozhu-ride',
    'tongcheng-taxi-hitch',
    'ctrip-train',
    'didi-station-bus'
  ];
  const TRAVEL_HOTEL_FALLBACK = [
    'fliggy-scenic-tickets',
    'fliggy-hotel',
    'tongcheng-hotel',
    'meituan-hotel',
    'fliggy-luxury-hotel',
    'ctrip-car-rental'
  ];
  const FLIGHTS_FALLBACK = [
    'meituan-flight',
    'didi-flight',
    'ctrip-train',
    'fliggy-hotel',
    'didi-ride'
  ];
  const HK_FALLBACK = [
    'klook-hk-airport-express',
    'klook-hk-macau-ferry',
    'klook-hk-octopus',
    'klook-hk-peak-ngongping',
    'ctrip-hk-hotel',
    'airalo-hong-kong-esim'
  ];
  const MACAU_FALLBACK = [
    'klook-hk-macau-ferry',
    'ctrip-macau-hotel',
    'klook-macau-tickets',
    'tongcheng-outbound-hotel',
    'airalo-global-esim',
    'ctrip-forex-exchange'
  ];
  const JAPAN_FALLBACK = [
    'klook-japan-usj-osaka',
    'klook-japan-tokyo-skyliner',
    'klook-japan-jr-pass',
    'ctrip-japan-hotel',
    'airalo-global-esim',
    'welcome-pickups-airport-transfer'
  ];
  const OUTBOUND_FALLBACK = [
    'klook-china-inbound-esim',
    'ctrip-international-flight',
    'ctrip-global-hotel',
    'klook-singapore-uss-gardens',
    'airalo-global-esim',
    'qeeq-global-car'
  ];
  const SCENE_HINTS = [
    [/回国|入境中国|外卡绑|外籍来华|内地漫游|China eSIM/i, ['klook-china-inbound-esim', 'airalo-china-inbound-esim', 'yesim-china-asia-esim']],
    [/金光飞航|喷射飞航|港澳船票|港澳码头|氹仔码头|外港码头/, ['klook-hk-macau-ferry', 'klook-macau-tickets']],
    [/山顶缆车|太平山|昂坪360|水晶缆车|维港/, ['klook-hk-peak-ngongping', 'ctrip-hk-disneyland']],
    [/迪士尼/, ['ctrip-hk-disneyland']],
    [/海洋公园/, ['ctrip-hk-ocean-park']],
    [/八达通|octopus/i, ['klook-hk-octopus', 'klook-hk-airport-express']],
    [/港铁|机场快线|香港地铁|mtr/i, ['klook-hk-airport-express', 'klook-hk-octopus', 'klook-hk-macau-ferry']],
    [/澳门|威尼斯人|伦敦人|巴黎人|金沙|银河|新濠|永利|美高梅/, ['klook-hk-macau-ferry', 'ctrip-macau-hotel', 'klook-macau-tickets']],
    [/环球影城|USJ|关西|大阪|京都|Haruka/i, ['klook-japan-usj-osaka', 'ctrip-japan-hotel', 'klook-japan-jr-pass']],
    [/日本|东京|北海道|冲绳|Skyliner|成田|羽田/i, ['klook-japan-tokyo-skyliner', 'klook-japan-jr-pass', 'ctrip-japan-hotel']],
    [/韩国|首尔|济州|釜山|仁川|AREX|T-money/i, ['klook-korea-arex-tmoney', 'ctrip-korea-hotel', 'klook-outbound-deals']],
    [/新加坡|圣淘沙|樟宜|滨海湾/, ['klook-singapore-uss-gardens', 'ctrip-singapore-hotel', 'gocity-sightseeing-pass']],
    [/泰国|曼谷|普吉|清迈|兔子卡|BTS/i, ['klook-thailand-bangkok-bts', 'welcome-pickups-airport-transfer', 'tongcheng-global-hotel-early']],
    [/马来西亚|吉隆坡|巴厘岛|东南亚/, ['ctrip-singapore-hotel', 'intui-airport-hotel-transfer', 'tongcheng-global-hotel-early']],
    [/台湾|台北|高雄|台铁|台湾高铁|悠游卡|桃园/, ['kkday-taiwan-easycard-mrt', 'klook-tw-highspeed-rail', 'klook-outbound-deals']],
    [/欧洲|申根|英国|伦敦|巴黎|瑞士|意大利|德国|美国|纽约/, ['klook-eu-rail-pass', 'gocity-london-paris-ny-pass', 'autoeurope-car-rental', 'welcome-pickups-airport-transfer']],
    [/航班延误|取消赔偿|索赔|EC261/i, ['compensair-eu-flight-claim', 'airhelp-flight-claim']],
    [/邮轮|游轮|加勒比|魔都号|光谱号|MSC/i, ['gigsky-cruise-inflight-esim', 'ctrip-cruise']],
    [/88vip|万豪|希尔顿|洲际|凯悦|高星酒店|囤房/i, ['fliggy-88vip-hotel', 'fliggy-hotel-pass']],
    [/上海.*(?:酒店|住宿|文旅|迪士尼)|迪士尼.*上海/, ['ctrip-shanghai-hotel', 'fliggy-scenic-tickets']],
    [/广州.*(?:酒店|住宿|文旅|长隆)|长隆/, ['ctrip-guangzhou-hotel', 'fliggy-scenic-tickets']],
    [/电影|影城|猫眼|淘票票|观影/, ['movie-tickets']],
    [/买药|药店|药房|医保/, ['meituan-pharmacy']],
    [/屈臣氏/, ['watsons-shangou']],
    [/快递|寄件|顺丰|菜鸟/, ['parcel-shipping']],
    [/视频会员|腾讯视频|爱奇艺|优酷|B站|音乐会员|话费/, ['member-cards']],
    [/瑞幸|星巴克|喜茶|奈雪|霸王茶姬|茶百道|古茗|咖啡|奶茶|茶饮/, ['meituan-drinks-cafe', 'jd-drinks-cafe']],
    [/云服务器|轻量服务器|阿里云|腾讯云|建站|域名|大模型|百炼|千问|OpenClaw|算力/i, ['aliyun-cloud-deals', 'tencent-lighthouse-cn', 'aliyun-openclaw-agent']],
    [/跨境收款|万里汇|WorldFirst|出海收款|外贸收款|亚马逊收款|联盟收款/i, ['worldfirst-developer-account', 'worldfirst-ecommerce-account']],
    [/外币|换汇|结售汇|现钞|电汇|跨境汇款/, ['ctrip-forex-exchange', 'worldfirst-developer-account']]
  ];
  const NAME_TO_KEY = {
    '特惠门票': 'scenic_tickets_promotion',
    '飞猪门票': 'fliggy_tickets',
    '美团团购': 'meituan_tuangou',
    '同程内部价': 'tongcheng_internal_hotel',
    '美团酒店': 'hotel_distribution',
    '美团外卖': 'meituan_waimai',
    '飞猪天天特惠': 'fliggy_daily_hotel',
    '天天特惠': 'fliggy_daily_hotel',
    '美团闪购': 'meituan_shangou',
    '滴滴打车': 'didi_taxi',
    '特惠电影票': 'movie_tickets',
    '拼多多领券': 'pdd_coupon_center',
    '拼多多秒杀': 'pdd_flash_sale',
    '京东外卖': 'jd_waimai',
    '饿了么': 'eleme_waimai',
    '京东团购': 'jd_tuangou',
    '瑞幸咖啡': 'luckin_coffee',
    '大牌饮品券': 'meituan_drinks_hub',
    '京东冰饮': 'jd_drinks',
    '滴滴订房': 'didi_hotel',
    '奈雪的茶': 'nayuki_tea',
    '喜茶点餐': 'heytea_order',
    '花小猪打车': 'huaxiaozhu_taxi',
    '肯德基点餐': 'kfc_order',
    '飞猪民宿特惠': 'fliggy_homestay',
    '民宿特惠': 'fliggy_homestay',
    '星巴克点餐': 'starbucks_order',
    '滴滴代驾': 'didi_daijia',
    '百果园水果': 'pagoda_fruit',
    '美团屈臣氏': 'meituan_watsons',
    '汉堡王点餐': 'burgerking_order',
    '必胜客点餐': 'pizzahut_order'
  };

  const escapeHtml = value => String(value ?? '').replace(/[&<>"']/g, char => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[char]);

  function extractKeysFromText(rawText) {
    const raw = String(rawText || '').replace(/\r\n?/g, '\n');
    const out = new Set();
    for (const m of raw.matchAll(/[a-z][a-z0-9_]+/gi)) {
      out.add(m[0].toLowerCase());
    }
    for (const [cnName, key] of Object.entries(NAME_TO_KEY)) {
      if (raw.includes(cnName)) out.add(key);
    }
    return out;
  }

  function extractActivityKeys(activity) {
    const chunks = [activity.relatedCoupons];
    for (const field of ['awardDesc', 'award_desc', 'pathDesc', 'offer', 'participation']) {
      const val = String(activity[field] || '');
      for (const m of val.matchAll(/^\s*关联领券[：:]\s*(.+)$/gm)) chunks.push(m[1]);
      for (const m of val.matchAll(/(?:^|\n)\s*【关联领券跳转】([\s\S]*?)(?=\n\s*【|$)/g)) chunks.push(m[1]);
    }
    return extractKeysFromText(chunks.flat().filter(Boolean).join(' '));
  }

  function scopeMatches(activityScope, offerScope) {
    if (activityScope === 'hong-kong') return offerScope === 'hong-kong' || offerScope === 'outbound';
    if (activityScope === 'outbound') return offerScope === 'outbound';
    return offerScope === 'domestic';
  }

  function matchOffers(activity, today = new Intl.DateTimeFormat('sv-SE', {
    timeZone: 'Asia/Shanghai'
  }).format(new Date()), options = {}) {
    if (!activity || ['ended', 'unavailable'].includes(activity.status)) return [];
    const end = String(activity.validTo || activity.endDate || '').slice(0, 10);
    if (/^\d{4}-\d{2}-\d{2}$/.test(end) && end < today) return [];

    const minCount = options.minCount ?? 4;
    const maxCount = options.maxCount ?? 6;
    const available = (global.CPS_OFFERS || []).filter(offer => !offer.expires || offer.expires >= today);
    if (!available.length) return [];

    const title = String(activity.title || '');
    const region = `${activity.region || ''} ${title}`.replace(/美国运通/g, '');
    const scope = /香港|港澳/.test(region)
      ? 'hong-kong'
      : (activity.audienceScope === 'international' || overseas.test(region) ? 'outbound' : 'domestic');

    const primary = [title, activity.consumeChannel, activity.channel, activity.bankName].filter(Boolean).join(' ').toLowerCase();
    const tags = Array.isArray(activity.tags) ? activity.tags.join(' ') : String(activity.tags || '');
    const body = [activity.desc, activity.pathDesc, tags].filter(Boolean).join(' ').toLowerCase();
    const combinedText = `${region} ${primary} ${body}`;
    const keys = extractActivityKeys(activity);

    const byId = new Map(available.map(o => [o.offer_id, o]));
    const hintedIds = [];
    for (const [pattern, oids] of SCENE_HINTS) {
      if (pattern.test(combinedText)) {
        for (const oid of oids) {
          const cand = byId.get(oid);
          if (cand && scopeMatches(scope, cand.region_scope) && !hintedIds.includes(oid)) {
            hintedIds.push(oid);
          }
        }
      }
    }

    const scored = [];
    for (const offer of available) {
      const explicit = (offer.keys || []).some(key => keys.has(key));
      const hinted = hintedIds.includes(offer.offer_id);
      if (!explicit && !scopeMatches(scope, offer.region_scope)) continue;
      const direct = (offer.match_keywords || []).some(word => primary.includes(String(word).toLowerCase()));
      const contextual = (offer.match_keywords || []).some(word => body.includes(String(word).toLowerCase()));
      if (explicit || hinted || direct || contextual) {
        scored.push({
          offer,
          rank: explicit ? 0 : ((hinted || direct) ? 1 : 2),
          hintOrder: hinted ? hintedIds.indexOf(offer.offer_id) : 99
        });
      }
    }
    scored.sort((a, b) => (a.rank - b.rank) || (a.hintOrder - b.hintOrder));

    const chosen = [];
    const seen = new Set();
    for (const { offer } of scored) {
      if (!seen.has(offer.offer_id)) {
        seen.add(offer.offer_id);
        chosen.push(offer);
        if (chosen.length >= maxCount) break;
      }
    }

    if (scope === 'domestic') {
      const aggregates = AGGREGATE_IDS.map(id => byId.get(id)).filter(Boolean);
      const priorityIds = HOTEL_INTENT.test(combinedText) ? ['jutuike-hotel-hub'] :
        (FOOD_INTENT.test(combinedText) ? ['jutuike-meituan-hidden', 'jutuike-meituan-picks', 'jutuike-taobao-flash'] :
        (SHOPPING_INTENT.test(combinedText) ? ['jutuike-taobao-flash', 'jutuike-meituan-hidden', 'jutuike-mall'] : []));
      if (FOOD_INTENT.test(combinedText) && /打车|滴滴|出行/.test(combinedText)) priorityIds.splice(2);
      const priority = priorityIds.map(id => byId.get(id)).filter(Boolean);
      if (priority.length) {
        chosen.splice(0, chosen.length, ...priority, ...chosen.filter(offer => !priorityIds.includes(offer.offer_id)));
        priorityIds.forEach(id => seen.add(id));
      } else if (!chosen.length) {
        return aggregates.slice(0, Math.min(4, maxCount));
      }
      if (chosen.length >= minCount) return chosen.slice(0, maxCount);
    }

    if (chosen.length < minCount) {
      let fallbackOrder = DOMESTIC_FALLBACK;
      if (scope === 'hong-kong') {
        fallbackOrder = HK_FALLBACK;
      } else if (scope === 'outbound') {
        if (/澳门|澳門|金沙|威尼斯人|银河|新濠/.test(region)) fallbackOrder = MACAU_FALLBACK;
        else if (/日本|东京|大阪|京都|北海道|冲绳/.test(region)) fallbackOrder = JAPAN_FALLBACK;
        else fallbackOrder = OUTBOUND_FALLBACK;
      } else if (/地铁|公交|乘车|打车|网约车|出行|滴滴|高德|t3|花小猪|单车|高铁|火车|12306/i.test(combinedText)) {
        fallbackOrder = RIDES_FALLBACK;
      } else if (/机票|航空|航班|南航|东航|国航|海航|飞常准|机场/.test(combinedText)) {
        fallbackOrder = FLIGHTS_FALLBACK;
      } else if (/酒店|住宿|民宿|文旅|景区|门票|乐园|旅游|度假|温泉|滑雪/.test(combinedText)) {
        fallbackOrder = TRAVEL_HOTEL_FALLBACK;
      } else if (shoppingHint.test(combinedText) || /数码|家电|百货/.test(combinedText)) {
        fallbackOrder = SHOPPING_FALLBACK;
      } else if (/餐饮|外卖|美食|堂食|火锅|烧烤|茶饮|咖啡|奶茶|肯德基|麦当劳|必胜客|团购/.test(combinedText)) {
        fallbackOrder = FOOD_FALLBACK;
      }
      if (scope === 'domestic' && FOOD_INTENT.test(combinedText) && !HOTEL_INTENT.test(combinedText)) {
        fallbackOrder = ['jutuike-meituan-hidden', 'jutuike-meituan-picks', 'jutuike-taobao-flash', 'jutuike-mall', ...fallbackOrder];
      }
      const target = Math.max(minCount, Math.min(5, maxCount));
      for (const oid of fallbackOrder) {
        const offer = byId.get(oid);
        if (offer && !seen.has(oid)) {
          seen.add(oid);
          chosen.push(offer);
          if (chosen.length >= target) break;
        }
      }
      if (chosen.length < minCount) {
        for (const oid of DOMESTIC_FALLBACK) {
          const offer = byId.get(oid);
          if (offer && !seen.has(oid) && scopeMatches(scope, offer.region_scope)) {
            seen.add(oid);
            chosen.push(offer);
            if (chosen.length >= minCount) break;
          }
        }
      }
    }

    return chosen.slice(0, maxCount);
  }

  function isCouponRuleGroup(title, items) {
    return /关联领券/.test(String(title || '')) || (Array.isArray(items) && items.length > 0 &&
      items.every(item => /^\s*关联领券[：:]/.test(String(item || ''))));
  }

  function stripCouponBlock(text) {
    return String(text || '').replace(/(?:^|\n)\s*【关联领券跳转】[\s\S]*?(?=\n\s*【|$)/g, '')
      .replace(/^\s*关联领券[：:][^\n]*$/gm, '').replace(/\n{3,}/g, '\n\n').trim();
  }

  function renderRuleCouponButtons(rawText, activity) {
    const keys = extractKeysFromText(rawText);
    const available = global.CPS_OFFERS || [];
    let matched = available.filter(offer => (offer.keys || []).some(k => keys.has(k)));
    if (!matched.length && activity) {
      matched = matchOffers(activity, undefined, { minCount: 0, maxCount: 4 });
    }
    if (!matched.length) return '';
    const btns = matched.slice(0, 4).map(offer =>
      `<a class="jtk-coupon-item" href="/go/${escapeHtml(offer.offer_id)}" target="_blank" rel="sponsored nofollow noopener">` +
      `<span class="jtk-coupon-label">${TICKET_SVG}<span>${escapeHtml(offer.title)}</span></span>` +
      `<span class="jtk-coupon-go" aria-hidden="true">去领券 ↗</span></a>`
    ).join('');
    return `<div class="jtk-coupon-grid is-inline-rule">${btns}</div>`;
  }

  function render(activity) {
    const matches = matchOffers(activity);
    if (!matches.length) return '';
    const cards = matches.map(offer =>
      '<div class="jtk-coupon-entry">' +
      `<a class="jtk-coupon-item" href="/go/${escapeHtml(offer.offer_id)}" target="_blank" rel="${REL}">` +
      `<span class="jtk-coupon-label">${TICKET_SVG}<span>${escapeHtml(offer.title)}</span></span>` +
      `<span class="jtk-coupon-go" aria-hidden="true">去领券 ↗</span></a>` +
      (offer.backup_url ? `<a class="jtk-backup-link" href="/go/${escapeHtml(offer.offer_id)}?backup=1" target="_blank" rel="${REL}">打不开？切换备用链接 ↗</a>` : '') + '</div>'
    ).join('');
    return (
      '<aside class="jtk-partner-box" data-nosnippet aria-label="相关领券">' +
      '<div class="jtk-partner-head"><strong>热门叠加领券入口（先领券再支付享双重优惠）</strong>' +
      '<a class="jtk-partner-more" href="/coupons.html" target="_blank" rel="noopener noreferrer">全部领券 ↗</a></div>' +
      `<div class="jtk-coupon-grid">${cards}</div>` +
      '<p class="jtk-partner-note">先领上方平台优惠券，结账选择本活动对应银行卡或支付方式可享双重省钱（部分含推广合作，以收银台实际抵扣为准）。</p>' +
      '</aside>'
    );
  }

  const api = { isCouponRuleGroup, stripCouponBlock, renderRuleCouponButtons, matchOffers, render };
  global.JutuikePartner = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
