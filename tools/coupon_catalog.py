"""Render the reviewed coupon catalog and expose one routing map for the site."""
import json
import re
from datetime import date
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

from site_topic_menu import MENU_ASSETS, topic_menu

ROOT = Path(__file__).resolve().parents[1]
CHANNEL = "yangmaozhushou"
PROVIDER_CHANNELS = {
    "jutuike": "yangmaozhushou_jtk",
    "yunzhan": "yangmaozhushouyz",
    "ctrip": "yangmaozhushou_ctrip",
    "travelpayouts": "yangmaozhushou_tp",
    "aliyun": "yangmaozhushou_aliyun",
    "tencent": "yangmaozhushou_tencent",
    "worldfirst": "yangmaozhushou_wf",
}
REL = 'rel="sponsored nofollow noopener noreferrer"'
CENTER = "/coupons.html"
AGGREGATE_IDS = ("jutuike-meituan-hidden", "jutuike-taobao-flash", "jutuike-mall", "jutuike-hotel-hub", "jutuike-meituan-picks")
HOTEL_INTENT = re.compile(r"酒店|住宿|民宿|订房")
FOOD_INTENT = re.compile(r"餐饮|外卖|美食|到店|咖啡|奶茶|茶饮|本地生活")
SHOPPING_INTENT = re.compile(r"淘宝|天猫|闪购|商超|超市|便利店|日用品|即时零售|百货")
CATEGORIES = {
    "food": ("餐饮美食", "外卖红包与到店餐饮团购分开核销，先领平台神券再在收银台叠加银行卡或微信立减金。"),
    "rides": ("打车出行", "建议先用同一路线对比券后预估价，再核对网约车、一口价或站点接驳券的可用时段。"),
    "hotels": ("酒店住宿", "按同房型、含早与免费取消规则对比券后总价，景区门票注意预约入园时段。"),
    "flights": ("机票火车", "对照含税票价、托运行李额度与退改签条款，确认银行立减是否支持第三方收银台。"),
    "outbound": ("港澳及出境游", "核对结算币种、有效期与电子凭证出票时间，配合境外高返现信用卡或支付宝跨境满减更省。"),
    "life": ("生活权益", "网购补贴券、特惠电影票、影音会员直充与特价寄件，下单前核对适用规格与账号规则。"),
}
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
OVERSEAS = re.compile(
    r"香港|港澳|澳[门門]|台[湾灣]|境外|海外|出[境国]|国际航班|国际酒店|日本|韩国|泰国|新加坡|马来西亚|欧洲|美国|英国|澳洲|澳大利亚|新西兰|加拿大|阿联酋|迪拜|Trip\.com|Agoda|Klook|KKday",
    re.I,
)
REGIONS = {"domestic", "hong-kong", "outbound", "international"}

DOMESTIC_FALLBACK_ORDER = (
    "meituan-delivery",
    "eleme-delivery",
    "jd-delivery",
    "didi-ride",
    "jd-mall-subsidy",
    "pdd-coupon-center",
    "meituan-tuangou",
    "fliggy-hotel",
)
FOOD_FALLBACK_ORDER = (
    "meituan-delivery",
    "eleme-delivery",
    "jd-delivery",
    "meituan-tuangou",
    "meituan-drinks-cafe",
    "taobao-shangou",
)
SHOPPING_FALLBACK_ORDER = (
    "jd-mall-subsidy",
    "pdd-coupon-center",
    "jd-miaosha",
    "meituan-shangou",
    "taobao-shangou",
    "meituan-delivery",
)
RIDES_FALLBACK_ORDER = (
    "didi-ride",
    "t3-ride",
    "huaxiaozhu-ride",
    "tongcheng-taxi-hitch",
    "ctrip-train",
    "didi-station-bus",
)
TRAVEL_HOTEL_FALLBACK_ORDER = (
    "fliggy-scenic-tickets",
    "fliggy-hotel",
    "tongcheng-hotel",
    "meituan-hotel",
    "fliggy-luxury-hotel",
    "ctrip-car-rental",
)
FLIGHTS_FALLBACK_ORDER = (
    "meituan-flight",
    "didi-flight",
    "ctrip-train",
    "fliggy-hotel",
    "didi-ride",
)
HK_FALLBACK_ORDER = (
    "klook-hk-airport-express",
    "klook-hk-macau-ferry",
    "klook-hk-octopus",
    "klook-hk-peak-ngongping",
    "ctrip-hk-hotel",
    "airalo-hong-kong-esim",
)
MACAU_FALLBACK_ORDER = (
    "klook-hk-macau-ferry",
    "ctrip-macau-hotel",
    "klook-macau-tickets",
    "tongcheng-outbound-hotel",
    "airalo-global-esim",
    "ctrip-forex-exchange",
)
JAPAN_FALLBACK_ORDER = (
    "klook-japan-usj-osaka",
    "klook-japan-tokyo-skyliner",
    "klook-japan-jr-pass",
    "ctrip-japan-hotel",
    "airalo-global-esim",
    "welcome-pickups-airport-transfer",
)
OUTBOUND_FALLBACK_ORDER = (
    "klook-china-inbound-esim",
    "ctrip-international-flight",
    "ctrip-global-hotel",
    "klook-singapore-uss-gardens",
    "airalo-global-esim",
    "qeeq-global-car",
)

SCENE_HINTS = (
    (re.compile(r"回国|入境中国|外卡绑|外籍来华|内地漫游|China eSIM", re.I), ("klook-china-inbound-esim", "airalo-china-inbound-esim", "yesim-china-asia-esim")),
    (re.compile(r"金光飞航|喷射飞航|港澳船票|港澳码头|氹仔码头|外港码头"), ("klook-hk-macau-ferry", "klook-macau-tickets")),
    (re.compile(r"山顶缆车|太平山|昂坪360|水晶缆车|维港"), ("klook-hk-peak-ngongping", "ctrip-hk-disneyland")),
    (re.compile(r"迪士尼"), ("ctrip-hk-disneyland",)),
    (re.compile(r"海洋公园"), ("ctrip-hk-ocean-park",)),
    (re.compile(r"八达通|octopus", re.I), ("klook-hk-octopus", "klook-hk-airport-express")),
    (re.compile(r"港铁|机场快线|香港地铁|mtr", re.I), ("klook-hk-airport-express", "klook-hk-octopus", "klook-hk-macau-ferry")),
    (re.compile(r"澳门|威尼斯人|伦敦人|巴黎人|金沙|银河|新濠|永利|美高梅"), ("klook-hk-macau-ferry", "ctrip-macau-hotel", "klook-macau-tickets")),
    (re.compile(r"环球影城|USJ|关西|大阪|京都|Haruka", re.I), ("klook-japan-usj-osaka", "ctrip-japan-hotel", "klook-japan-jr-pass")),
    (re.compile(r"日本|东京|北海道|冲绳|Skyliner|成田|羽田", re.I), ("klook-japan-tokyo-skyliner", "klook-japan-jr-pass", "ctrip-japan-hotel")),
    (re.compile(r"韩国|首尔|济州|釜山|仁川|AREX|T-money", re.I), ("klook-korea-arex-tmoney", "ctrip-korea-hotel", "klook-outbound-deals")),
    (re.compile(r"新加坡|圣淘沙|樟宜|滨海湾"), ("klook-singapore-uss-gardens", "ctrip-singapore-hotel", "gocity-sightseeing-pass")),
    (re.compile(r"泰国|曼谷|普吉|清迈|兔子卡|BTS", re.I), ("klook-thailand-bangkok-bts", "welcome-pickups-airport-transfer", "tongcheng-global-hotel-early")),
    (re.compile(r"马来西亚|吉隆坡|巴厘岛|东南亚"), ("ctrip-singapore-hotel", "intui-airport-hotel-transfer", "tongcheng-global-hotel-early")),
    (re.compile(r"台湾|台北|高雄|台铁|台湾高铁|悠游卡|桃园"), ("kkday-taiwan-easycard-mrt", "klook-tw-highspeed-rail", "klook-outbound-deals")),
    (re.compile(r"欧洲|申根|英国|伦敦|巴黎|瑞士|意大利|德国|美国|纽约"), ("klook-eu-rail-pass", "gocity-london-paris-ny-pass", "autoeurope-car-rental", "welcome-pickups-airport-transfer")),
    (re.compile(r"航班延误|取消赔偿|索赔|EC261", re.I), ("compensair-eu-flight-claim", "airhelp-flight-claim")),
    (re.compile(r"邮轮|游轮|加勒比|魔都号|光谱号|MSC", re.I), ("gigsky-cruise-inflight-esim", "ctrip-cruise")),
    (re.compile(r"88vip|万豪|希尔顿|洲际|凯悦|高星酒店|囤房", re.I), ("fliggy-88vip-hotel", "fliggy-hotel-pass")),
    (re.compile(r"上海.*(?:酒店|住宿|文旅|迪士尼)|迪士尼.*上海"), ("ctrip-shanghai-hotel", "fliggy-scenic-tickets")),
    (re.compile(r"广州.*(?:酒店|住宿|文旅|长隆)|长隆"), ("ctrip-guangzhou-hotel", "fliggy-scenic-tickets")),
    (re.compile(r"电影|影城|猫眼|淘票票|观影"), ("movie-tickets",)),
    (re.compile(r"买药|药店|药房|医保"), ("meituan-pharmacy",)),
    (re.compile(r"屈臣氏"), ("watsons-shangou",)),
    (re.compile(r"快递|寄件|顺丰|菜鸟"), ("parcel-shipping",)),
    (re.compile(r"视频会员|腾讯视频|爱奇艺|优酷|B站|音乐会员|话费"), ("member-cards",)),
    (re.compile(r"瑞幸|星巴克|喜茶|奈雪|霸王茶姬|茶百道|古茗|咖啡|奶茶|茶饮"), ("meituan-drinks-cafe", "jd-drinks-cafe")),
    (re.compile(r"云服务器|轻量服务器|阿里云|腾讯云|建站|域名|大模型|百炼|千问|OpenClaw|算力", re.I), ("aliyun-cloud-deals", "tencent-lighthouse-cn", "aliyun-openclaw-agent")),
    (re.compile(r"跨境收款|万里汇|WorldFirst|出海收款|外贸收款|亚马逊收款|联盟收款", re.I), ("worldfirst-developer-account", "worldfirst-ecommerce-account")),
    (re.compile(r"外币|换汇|结售汇|现钞|电汇|跨境汇款"), ("ctrip-forex-exchange", "worldfirst-developer-account")),
)

TICKET_SVG = (
    '<svg class="jtk-coupon-ico" viewBox="0 0 20 20" fill="none" stroke="currentColor" '
    'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M3 6.5A1.5 1.5 0 0 1 4.5 5h11A1.5 1.5 0 0 1 17 6.5v1.6a1.9 1.9 0 0 0 0 3.8v1.6a1.5 1.5 0 0 1-1.5 1.5h-11A1.5 1.5 0 0 1 3 13.5v-1.6a1.9 1.9 0 0 0 0-3.8V6.5Z"/>'
    '<path d="M8.5 5.5v9" stroke-dasharray="2 2"/></svg>'
)


def read_catalog(root=ROOT):
    return json.loads((root / "config/cps-offers.json").read_text(encoding="utf-8"))


def choose_provider(offer, day):
    comparison = offer.get("commission_comparison") or {}
    if comparison.get("same_customer_terms") is not True:
        return offer.get("active_provider")
    results = {}
    for provider in ("jutuike", "yunzhan"):
        source = offer.get(f"{provider}_rate_and_url") or {}
        metrics = (comparison.get("settled_metrics") or {}).get(provider) or {}
        clicks = metrics.get("eligible_clicks", 0)
        orders = metrics.get("settled_orders", 0)
        commission = metrics.get("net_commission_cny", -1)
        expected_ch = PROVIDER_CHANNELS[provider]
        if (
            not source.get("url") or source.get("channel") != expected_ch or
            day < (source.get("start") or "") or day > (source.get("expires") or "9999-12-31") or
            not isinstance(clicks, int) or not isinstance(orders, int) or
            not isinstance(commission, (int, float)) or not 0 < orders <= clicks or commission < 0
        ):
            return offer.get("active_provider")
        results[provider] = (commission / clicks, commission / orders)
    current = offer.get("active_provider")
    return max(results, key=lambda provider: (results[provider], provider == current))


def active_offers(as_of, root=ROOT):
    day = as_of.isoformat()
    catalog = read_catalog(root)
    if catalog.get("channel") != CHANNEL or catalog.get("provider_channels") != PROVIDER_CHANNELS:
        raise ValueError("Affiliate channel mismatch")
    offers = []
    seen = set()
    for offer in catalog["offers"]:
        slug = offer["offer_id"]
        if not SLUG.fullmatch(slug) or len(slug) > 80 or slug in seen:
            raise ValueError(f"Invalid or duplicate offer ID: {slug}")
        seen.add(slug)
        if offer["category"] not in CATEGORIES or offer["region_scope"] not in REGIONS:
            raise ValueError(f"Invalid category or region for {slug}")
        for field in ("title", "audience", "discount", "stacking", "coupon_rule_summary", "checked"):
            if not offer[field].strip():
                raise ValueError(f"Missing {field} for {slug}")
        configured = offer.get("active_provider")
        provider = choose_provider(offer, day)
        if not provider:
            continue
        source = offer.get(f"{provider}_rate_and_url") or {}
        if provider != configured:
            offer = {**offer, "active_provider": provider, "active_url": source.get("url", "")}
        expected_channel = PROVIDER_CHANNELS.get(provider)
        url = urlsplit(offer["active_url"])
        if (not expected_channel or source.get("channel") != expected_channel or source.get("url") != offer["active_url"] or
                url.scheme != "https" or not url.hostname or url.hostname == "bank.vooqqqm.com" or
                url.username or url.password or url.port):
            raise ValueError(f"Unverified tracking link for {slug}")
        start = source.get("start", "")
        expires = source.get("expires")
        if expires:
            date.fromisoformat(expires)
        date.fromisoformat(offer["checked"])
        if (not start or start <= day) and (not expires or expires >= day):
            offers.append(offer)
    return offers


def activity_scope(title, region, entry):
    text = f"{region} {title}".replace("美国运通", "")
    if re.search(r"香港|港澳", text):
        return "hong-kong"
    if str(entry.get("audienceScope") or "").lower() == "international" or OVERSEAS.search(text):
        return "outbound"
    return "domestic"


def coupon_keys(entry, offers):
    known = {key for offer in offers for key in offer.get("keys", [])}
    values = entry.get("relatedCoupons") or []
    values = list(values) if isinstance(values, list) else [values]
    for field in ("awardDesc", "pathDesc", "offer", "participation"):
        raw = str(entry.get(field) or "")
        values.extend(re.findall(r"(?m)^\s*关联领券[：:]\s*(.+)$", raw))
        values.extend(re.findall(r"(?:^|\n)\s*【关联领券跳转】([\s\S]*?)(?=\n\s*【|\Z)", raw))
    return sorted(set(re.findall(r"[a-z][a-z0-9_]+", " ".join(map(str, values)).lower())) & known)


def scope_matches(activity, offer):
    if activity == "hong-kong":
        return offer in {"hong-kong", "outbound"}
    if activity == "outbound":
        return offer == "outbound"
    return offer == "domestic"


def match_offers(entry, offers, min_count=4, max_count=6):
    if entry.get("status") in {"ended", "unavailable"}:
        return []
    title = str(entry.get("title") or entry.get("seo", {}).get("search_title") or "")
    region = str(entry.get("region") or "")
    region_title = f"{region} {title}".replace("美国运通", "")
    scope = activity_scope(title, region, entry)
    keys = set(coupon_keys(entry, offers))
    primary = " ".join(map(str, (title, entry.get("consumeChannel") or "", entry.get("channel") or "", entry.get("bankName") or ""))).lower()
    tag_values = entry.get("tags") or entry.get("rawTags") or []
    tags = " ".join(map(str, tag_values)) if isinstance(tag_values, list) else str(tag_values)
    body = f'{entry.get("desc") or ""} {entry.get("pathDesc") or ""} {tags}'.lower()
    combined_text = f"{region_title} {primary} {body}"

    by_id = {offer["offer_id"]: offer for offer in offers}
    hinted_ids = []
    for pattern, oids in SCENE_HINTS:
        if pattern.search(combined_text):
            for oid in oids:
                if oid in by_id and scope_matches(scope, by_id[oid]["region_scope"]) and oid not in hinted_ids:
                    hinted_ids.append(oid)

    scored = []
    for offer in offers:
        oid = offer["offer_id"]
        explicit = bool(keys.intersection(offer.get("keys", [])))
        hinted = oid in hinted_ids
        if not explicit and not scope_matches(scope, offer["region_scope"]):
            continue
        terms = [word.lower() for word in offer["match_keywords"]]
        direct = any(word in primary for word in terms)
        contextual = any(word in body for word in terms)
        if explicit or hinted or direct or contextual:
            rank = 0 if explicit else (1 if (hinted or direct) else 2)
            scored.append((rank, hinted_ids.index(oid) if hinted else 99, offer))

    scored.sort(key=lambda item: (item[0], item[1]))
    chosen = []
    seen = set()
    for _, _, offer in scored:
        oid = offer["offer_id"]
        if oid not in seen:
            seen.add(oid)
            chosen.append(offer)
            if len(chosen) >= max_count:
                break

    if scope == "domestic":
        aggregate = [by_id[oid] for oid in AGGREGATE_IDS if oid in by_id]
        if HOTEL_INTENT.search(combined_text):
            priority = [by_id["jutuike-hotel-hub"]] if "jutuike-hotel-hub" in by_id else []
        elif FOOD_INTENT.search(combined_text):
            priority = [by_id[oid] for oid in ("jutuike-meituan-hidden", "jutuike-meituan-picks", "jutuike-taobao-flash") if oid in by_id]
        elif SHOPPING_INTENT.search(combined_text):
            priority = [by_id[oid] for oid in ("jutuike-taobao-flash", "jutuike-meituan-hidden", "jutuike-mall") if oid in by_id]
        else:
            priority = []
        if FOOD_INTENT.search(combined_text) and re.search(r"打车|滴滴|出行", combined_text):
            priority = priority[:2]
        if priority:
            chosen = priority + [offer for offer in chosen if offer["offer_id"] not in {o["offer_id"] for o in priority}]
            seen.update(o["offer_id"] for o in priority)
        elif not chosen:
            return aggregate[:min(4, max_count)]
        if len(chosen) >= min_count:
            return chosen[:max_count]

    if len(chosen) < min_count:
        if scope == "hong-kong":
            fallback_ids = HK_FALLBACK_ORDER
        elif scope == "outbound":
            if re.search(r"澳门|澳門|金沙|威尼斯人|银河|新濠", region_title):
                fallback_ids = MACAU_FALLBACK_ORDER
            elif re.search(r"日本|东京|大阪|京都|北海道|冲绳", region_title):
                fallback_ids = JAPAN_FALLBACK_ORDER
            else:
                fallback_ids = OUTBOUND_FALLBACK_ORDER
        elif re.search(r"地铁|公交|乘车|打车|网约车|出行|滴滴|高德|T3|花小猪|单车|高铁|火车|12306", combined_text, re.I):
            fallback_ids = RIDES_FALLBACK_ORDER
        elif re.search(r"机票|航空|航班|南航|东航|国航|海航|飞常准|机场", combined_text):
            fallback_ids = FLIGHTS_FALLBACK_ORDER
        elif re.search(r"酒店|住宿|民宿|文旅|景区|门票|乐园|旅游|度假|温泉|滑雪", combined_text):
            fallback_ids = TRAVEL_HOTEL_FALLBACK_ORDER
        elif re.search(r"京东|拼多多|淘宝|天猫|网购|电商|购物|猫超|商超|超市|数码|家电|百货", combined_text):
            fallback_ids = SHOPPING_FALLBACK_ORDER
        elif re.search(r"餐饮|外卖|美食|堂食|火锅|烧烤|茶饮|咖啡|奶茶|肯德基|麦当劳|必胜客|团购", combined_text):
            fallback_ids = FOOD_FALLBACK_ORDER
        else:
            fallback_ids = DOMESTIC_FALLBACK_ORDER
        target = max(min_count, min(5, max_count))
        if scope == "domestic" and FOOD_INTENT.search(combined_text) and not HOTEL_INTENT.search(combined_text):
            fallback_ids = ("jutuike-meituan-hidden", "jutuike-meituan-picks", "jutuike-taobao-flash", "jutuike-mall") + tuple(fallback_ids)
        for oid in fallback_ids:
            offer = by_id.get(oid)
            if offer and oid not in seen:
                seen.add(oid)
                chosen.append(offer)
                if len(chosen) >= target:
                    break
        if len(chosen) < min_count:
            for oid in DOMESTIC_FALLBACK_ORDER:
                offer = by_id.get(oid)
                if offer and oid not in seen and scope_matches(scope, offer["region_scope"]):
                    seen.add(oid)
                    chosen.append(offer)
                    if len(chosen) >= min_count:
                        break

    return chosen[:max_count]


def render_activity_links(entry, offers):
    matches = match_offers(entry, offers)
    if not matches:
        return ""
    cards = "".join(
        '<div class="jtk-coupon-entry">'
        f'<a class="jtk-coupon-item" href="/go/{escape(offer["offer_id"])}" {REL} target="_blank">'
        f'<span class="jtk-coupon-label">{TICKET_SVG}<span>{escape(offer["title"])}</span></span>'
        '<span class="jtk-coupon-go" aria-hidden="true">去领券 ↗</span></a>'
        + (f'<a class="jtk-backup-link" href="/go/{escape(offer["offer_id"])}?backup=1" {REL} target="_blank">打不开？切换备用链接 ↗</a>' if offer.get("backup_url") else '')
        + '</div>' for offer in matches
    )
    return (
        '<aside class="jtk-partner-box" data-nosnippet aria-label="相关领券">'
        '<div class="jtk-partner-head"><strong>热门叠加领券入口（先领券再支付享双重优惠）</strong>'
        f'<a class="jtk-partner-more" href="{CENTER}" target="_blank" rel="noopener noreferrer">全部领券 ↗</a></div>'
        f'<div class="jtk-coupon-grid">{cards}</div>'
        '<p class="jtk-partner-note">先领上方平台优惠券，结账选择本活动对应银行卡或支付方式可享双重省钱（部分含推广合作，以收银台实际抵扣为准）。</p>'
        '</aside>'
    )


def coupon_center(offers, as_of_str="2026-12-25"):
    page_title = "银行优惠叠加领券中心：外卖打车机酒红包｜羊毛助手"
    description = (
        "汇总可与银行微信立减金、信用卡返现、云闪付及支付宝满减叠加使用的餐饮外卖、打车出行、"
        "酒店景区、机票高铁及港澳出境官方领券入口，附双重叠加实操规则与有效状态核验。"
    )
    canonical = f"https://bank.vooqqqm.com{CENTER}"
    aggregate_cards = []
    for oid, tag in zip(AGGREGATE_IDS, ("查隐藏大额券", "闪购免单红包", "全品类一站领券", "三平台酒店比价", "美团热门选品")):
        offer = next((item for item in offers if item["offer_id"] == oid), None)
        if not offer:
            continue
        aggregate_cards.append(
            '<article class="aggregate-card">'
            f'<span class="aggregate-tag">{tag}</span><h3>{escape(offer["title"])}</h3>'
            f'<p>{escape(offer["discount"])}</p><small>适用场景：{escape(offer["audience"])}</small>'
            '<div class="aggregate-actions">'
            f'<a class="coupon-cta" href="/go/{oid}" {REL} target="_blank">立即领券 ↗</a>'
            f'<a class="aggregate-backup" href="/go/{oid}?backup=1" {REL} target="_blank">打不开？切换备用链接 ↗</a>'
            '</div></article>'
        )
    aggregate_html = '<section class="aggregate-section" aria-labelledby="aggregate-title"><div class="coupon-section-head"><h2 id="aggregate-title">一站式聚合商城</h2><p>先选场景领平台券，再核对银行卡支付优惠。</p></div><div class="aggregate-grid">' + ''.join(aggregate_cards) + '</div></section>'

    nav, sections = [], []
    for key, (heading, intro) in CATEGORIES.items():
        selected = [offer for offer in offers if offer["category"] == key and offer.get("featured")][:60]
        nav.append(
            f'<a href="#{key}"><span>{heading}</span>'
            f'<span class="coupon-cat-count">{len(selected)}</span></a>'
        )
        cards = []
        for offer in selected:
            cards.append(
                '<article class="coupon-card">'
                f'<div class="coupon-card-top"><h3>{escape(offer["title"])}</h3>'
                '<span class="coupon-status-badge">已核验</span></div>'
                f'<div class="coupon-benefit-box">{escape(offer["discount"])}</div>'
                '<ul class="coupon-points">'
                f'<li><strong>适用场景：</strong>{escape(offer["audience"])}。{escape(offer["coupon_rule_summary"])}</li>'
                f'<li><strong>银行卡叠加：</strong>{escape(offer["stacking"])}</li>'
                '</ul>'
                '<div class="coupon-card-foot">'
                f'<span class="coupon-checked-date">核验于 {escape(offer["checked"])}</span>'
                f'<a class="coupon-cta" href="/go/{escape(offer["offer_id"])}" {REL} target="_blank">'
                f'立即查看{escape(offer["action"])} ↗</a>'
                '</div></article>'
            )
        content = f'<div class="coupon-grid">{"".join(cards)}</div>' if cards else '<p>暂无已核验的推广入口。</p>'
        sections.append(
            f'<section class="coupon-section" id="{key}">'
            f'<div class="coupon-section-head"><h2>{heading}</h2>'
            f'<p class="coupon-section-desc">{escape(intro)}</p></div>'
            f'{content}</section>'
        )

    faq_pairs = (
        (
            "平台优惠券和银行微信立减金、信用卡满减可以同时叠加吗？",
            "绝大多数情况下可以双重叠加。平台红包（如美团外卖券、滴滴打车券、飞猪或同程酒店券）属于商户订单层抵扣，只要扣减平台券后的实际应付金额仍达到银行立减金或云闪付满减门槛，在微信支付、支付宝或云闪付收银台选择对应银行卡即可触发二次立减。",
        ),
        (
            "使用叠加优惠下单后如果发生退款，银行立减金和平台券会退回吗？",
            "平台优惠券在有效期内整单全额退款通常会原路退回账户；银行微信立减金全额退款且立减金仍在有效期内一般也会退回，但若发生部分退款或刷卡随机立减活动名额已耗尽，部分银行视同已消耗一次资格，下单前建议先核对银行细则。",
        ),
        (
            "港澳及出境游预订酒店门票时，怎样搭配信用卡返现最划算？",
            "预订香港、澳门及海外酒店门票时，若参加境内银行境外线下刷卡返现，需注意区分线上预付与到店现付；若参加支付宝跨境满减或港卡线上签账回赠（如 HSBC Red、中银 Chill Card），在线上领券直付即可同时享受平台券与银行回赠。",
        ),
        (
            "为什么部分优惠券每个人看到的立减金额不一样？",
            "外卖、打车与OTA出行平台的日常神券包通常由平台根据用户所在城市、账号活跃度与时段动态发放，本页仅展示经人工核验的官方直达领券渠道，不虚标固定保底金额，实际券面以跳转后官方页面展示为准。",
        ),
    )

    faq_html = "".join(
        f'<div class="coupon-faq-item"><h3>{escape(q)}</h3><p>{escape(a)}</p></div>'
        for q, a in faq_pairs
    )

    schema = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "CollectionPage",
                "@id": f"{canonical}#webpage",
                "name": page_title,
                "description": description,
                "url": canonical,
                "inLanguage": "zh-CN",
                "dateModified": as_of_str,
                "isPartOf": {
                    "@type": "WebSite",
                    "@id": "https://bank.vooqqqm.com/#website",
                    "name": "羊毛助手·羊毛线报活动站",
                    "url": "https://bank.vooqqqm.com/",
                },
            },
            {
                "@type": "BreadcrumbList",
                "@id": f"{canonical}#breadcrumb",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "首页", "item": "https://bank.vooqqqm.com/"},
                    {"@type": "ListItem", "position": 2, "name": "优惠领券中心", "item": canonical},
                ],
            },
            {
                "@type": "FAQPage",
                "@id": f"{canonical}#faq",
                "mainEntity": [
                    {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                    for q, a in faq_pairs
                ],
            },
        ],
    }
    schema_json = json.dumps(schema, ensure_ascii=False).replace("<", "\\u003c")

    return f'''<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape(page_title)}</title>
  <meta name="description" content="{escape(description)}">
  <meta name="keywords" content="领券中心,外卖红包领取,滴滴打车优惠券,酒店满减券,银行立减金叠加,港澳旅游优惠券,羊毛助手">
  <meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1">
  <meta name="msvalidate.01" content="C09F13C155CD1821058CACBCDCA96FDE">
  <link rel="canonical" href="{canonical}">
  <meta property="og:locale" content="zh_CN">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="羊毛助手·羊毛线报活动站">
  <meta property="og:title" content="{escape(page_title)}">
  <meta property="og:description" content="{escape(description)}">
  <meta property="og:url" content="{canonical}">
  <meta property="og:image" content="https://bank.vooqqqm.com/assets/logo-lijianjin.png">
  <meta name="twitter:card" content="summary">
  <meta name="twitter:title" content="{escape(page_title)}">
  <meta name="twitter:description" content="{escape(description)}">
  <link rel="icon" href="/assets/logo-lijianjin.png" type="image/png">
  <link rel="preload" as="image" href="/assets/wechat-contact-qr.jpg">
  <link rel="stylesheet" href="/assets/styles.css?v=20270101-cps1">
  <link rel="stylesheet" href="/assets/theme.css?v=20270101-cps1">
  <link rel="stylesheet" href="/assets/coupon-center.css?v=20270101-cps4">
  <script type="application/ld+json">{schema_json}</script>
  <script defer src="/assets/privacy-consent.js?v=20261201-seo3"></script>
{MENU_ASSETS}
  <script defer src="https://yunmai.vooqqqm.com/s.js"></script>
</head>
<body class="coupon-page">
  <header class="site-header">
    <div class="site-header-inner">
      <div class="site-brand-bar">
        <a class="site-mobile-menu-btn" href="/#menu" aria-label="打开左侧菜单栏">
          <svg class="site-mobile-menu-icon" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true">
            <path d="M3 5h14M3 10h14M3 15h14"></path>
          </svg>
          <span>菜单栏</span>
        </a>
        <a class="site-brand" href="/">
          <span class="site-brand-mark" aria-hidden="true"><img src="/assets/logo-lijianjin.png" alt="" width="42" height="42"></span>
          <span class="site-brand-copy"><strong>羊毛助手·羊毛线报活动站</strong><small>银行优惠 / 微信立减金 / 信用卡返现</small></span>
        </a>
      </div>
      <nav class="site-nav" aria-label="主导航">
        <a class="site-nav-link" href="/">首页</a>
        <a class="site-nav-link is-active" href="{CENTER}" aria-current="page">领券中心</a>
        <a class="site-nav-link" href="/activities/topics/credit-card.html">信用卡活动</a>
{topic_menu()}
        <div class="site-nav-qr">
          <button type="button" class="site-nav-link site-nav-qr-btn" aria-haspopup="true" aria-expanded="false">加微信群 / 小程序</button>
          <div class="site-nav-qr-pop" role="region" aria-label="微信社群与小程序二维码">
            <img src="/assets/wechat-contact-qr.jpg" alt="个人微信二维码" width="200" height="286">
            <span>微信号 johnny-yema · 扫码免费进群</span>
          </div>
        </div>
        <a class="site-nav-link" href="/contact.html">联系方式</a>
      </nav>
    </div>
  </header>

  <main class="info-shell coupon-shell">
    <nav class="coupon-breadcrumb" aria-label="面包屑导航">
      <a href="/">首页</a>
      <span aria-hidden="true">/</span>
      <span>优惠领券中心</span>
    </nav>

    <section class="coupon-hero">
      <div class="coupon-hero-top">
        <div class="coupon-hero-copy">
          <span class="coupon-hero-kicker">先领平台券 · 再刷银行卡享双重立减</span>
          <h1>银行优惠叠加领券中心</h1>
          <p class="coupon-hero-desc">{escape(description)}</p>
          <div class="coupon-trust-pills">
            <span class="coupon-trust-pill"><i>✓</i> 官方直达 H5 核验</span>
            <span class="coupon-trust-pill"><i>✓</i> 支持叠加微信立减金 / 银行满减</span>
            <span class="coupon-trust-pill"><i>✓</i> 覆盖外卖 · 打车 · 机酒 · 港澳出境</span>
          </div>
        </div>
      </div>
      <p class="coupon-disclosure">透明披露：通过本页部分官方合作推广入口下单，本站可能获得联盟佣金（不增加您的任何支付成本）。实际券额、库存及叠加规则以各平台收银台实时显示为准，详见<a href="/disclaimer.html">合作与免责声明</a>。</p>
    </section>

    {aggregate_html}

    <section class="coupon-editorial-box" aria-label="2027春节酒店与出行专题"><h2>2027春节酒店与出行专题</h2><div class="coupon-related-hub"><a href="/activities/topics/cn-hotels-2027.html">国内春节订房</a><a href="/activities/topics/overseas-hotels-2027.html">港澳台与海外酒店</a><a href="/activities/topics/hk-mo-northbound-cny-2027.html">港澳居民北上</a><a href="/activities/topics/china-cny-inbound-hotels-2027.html">Chinese New Year in China</a></div></section>

    <nav class="coupon-categories" aria-label="券品分类">{"".join(nav)}</nav>

    {"".join(sections)}

    <section class="coupon-editorial-box" aria-labelledby="stacking-guide-title">
      <h2 id="stacking-guide-title">银行立减金 + 平台优惠券「双重省钱」核对指南</h2>
      <div class="coupon-method-grid">
        <div class="coupon-method-item">
          <h3>第一步：先领商户层红包券</h3>
          <p>在美团、饿了么、京东、滴滴或飞猪同程领券后加入订单，此时扣减的是「平台/商家优惠」，不会占用银行支付渠道优惠名额。</p>
        </div>
        <div class="coupon-method-item">
          <h3>第二步：核对扣券后实付门槛</h3>
          <p>银行微信立减金或云闪付满减按「提交到收银台的实付金额」计算门槛（例如满 20 减 5 需扣完外卖红包后实付仍满 20.01 元）。</p>
        </div>
        <div class="coupon-method-item">
          <h3>第三步：收银台切换达标银行卡</h3>
          <p>跳转到微信支付、支付宝或云闪付收银台时，手动展开付款卡列表，确认出现「立减 X 元」或银行营销提示后再完成付款。</p>
        </div>
      </div>
      <div class="coupon-related-hub">
        <a href="/activities/topics/shanghai-metro.html">上海地铁调价优惠</a>
        <a href="/activities/topics/shanghai-taxi.html">上海打车优惠汇总</a>
        <a href="/activities/topics/guangzhou-metro.html">广州地铁乘车优惠</a>
        <a href="/activities/topics/shenzhen-transit.html">深圳地铁与口岸交通</a>
        <a href="/activities/topics/beijing-transit.html">北京地铁公交优惠</a>
        <a href="/activities/topics/hk-mtr.html">香港地铁MTR优惠</a>
        <a href="/activities/topics/hk-hotels.html">香港澳门酒店优惠</a>
        <a href="/activities/topics/wechat-pay.html">微信立减金汇总</a>
        <a href="/activities/topics/alipay.html">支付宝银行卡满减</a>
        <a href="/activities/topics/unionpay.html">云闪付政府消费券</a>
        <a href="/activities/topics/credit-card.html">信用卡刷卡金返现</a>
        <a href="/activities/topics/hk-overseas.html">港卡与出境游返现</a>
      </div>
    </section>

    <section class="coupon-editorial-box" aria-labelledby="coupon-faq-title">
      <h2 id="coupon-faq-title">关于优惠券叠加的常见问题（FAQ）</h2>
      <div class="coupon-faq-list">{faq_html}</div>
    </section>
  </main>

  <footer class="site-footer">
    <div class="site-footer-bottom">
      <span>© 2026 羊毛助手·羊毛线报活动站</span>
      <a href="/">返回活动首页</a>
      <a href="/activities/">精选活动目录</a>
      <a href="/activities/topics/">银行与渠道专题</a>
      <a href="/sitemap.xml">站点地图</a>
      <a href="/about.html">关于我们</a>
      <a href="/editorial-policy.html">编辑规范</a>
      <a href="/terms.html">使用条款</a>
      <a href="/privacy.html">隐私政策</a>
      <a href="/disclaimer.html">合作披露</a>
      <a href="/contact.html">反馈无效券</a>
    </div>
  </footer>
</body>
</html>
'''


EVERGREEN_CATEGORIES = {"waimai", "dache", "travel", "creditcard"}


def extend_evergreen_routes(root, routes):
    config_file = root / "config/monetization.json"
    if not config_file.is_file():
        return
    config = json.loads(config_file.read_text(encoding="utf-8"))
    for item in config.get("evergreenCpsList", []):
        url = str(item.get("url") or "").strip()
        category = item.get("category")
        if not url or category not in EVERGREEN_CATEGORIES or url.startswith("/go/"):
            continue
        try:
            target = urlsplit(url)
            if (target.scheme != "https" or not target.hostname or target.hostname == "bank.vooqqqm.com"
                    or target.username or target.password or target.port):
                continue
        except ValueError:
            continue
        routes.setdefault(f"evergreen-{category}", {"url": url, "expires": None})


def generate(as_of, root=ROOT):
    offers = active_offers(as_of, root)
    routes = {}
    public = []
    for offer in offers:
        route = {
            "url": offer["active_url"],
            "expires": offer[f'{offer["active_provider"]}_rate_and_url'].get("expires"),
        }
        if offer.get("backup_url"):
            backup = urlsplit(offer["backup_url"])
            if backup.scheme != "https" or not backup.hostname or backup.username or backup.password or backup.port:
                raise ValueError(f"Invalid backup URL for {offer['offer_id']}")
            route["backup_url"] = offer["backup_url"]
        routes[offer["offer_id"]] = route
        public.append({
            **{k: offer[k] for k in ("offer_id", "title", "match_keywords", "region_scope")},
            "keys": offer.get("keys", []),
            "expires": route["expires"],
            "generic_fallback": offer.get("generic_fallback", False),
            **({"backup_url": offer["backup_url"]} if offer.get("backup_url") else {}),
        })
    extend_evergreen_routes(root, routes)
    (root / "assets/cps-routes.json").write_text(json.dumps({"routes": routes}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (root / "assets/cps-catalog.js").write_text(
        "window.CPS_OFFERS = " + json.dumps(public, ensure_ascii=False, indent=2) + ";\n", encoding="utf-8")
    (root / CENTER.lstrip("/")).write_text(coupon_center(offers, as_of.isoformat()), encoding="utf-8")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", type=date.fromisoformat, required=True)
    generate(parser.parse_args().as_of)
