"""Render the reviewed coupon catalog and expose one routing map for the site."""
import json
import re
from datetime import date
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
CHANNEL = "yangmaozhushou"
REL = 'rel="sponsored nofollow noopener"'
CENTER = "/coupons.html"
CATEGORIES = {
    "food": ("餐饮美食", "下单前先看配送方式、可用门店、起送金额和配送费。到店团购和外卖券通常各有独立使用条件。"),
    "rides": ("打车出行", "先用同一条路线比价，再看券适用的城市、时段和车型。预约、顺风车和实时叫车的券通常不能互换。"),
    "hotels": ("酒店住宿", "按同一房型、入住日期、早餐和退款条件比较券后总价。预售套餐下单前先核对可预约日期。"),
    "flights": ("机票火车", "对照含税总价、行李额度和退改费用。跨平台比价时请同时核对航班日期和舱位。"),
    "outbound": ("港澳及出境游", "预订前核对币种、适用地区与兑换规则。香港酒店可先按港岛、九龙及机场周边筛选，晚到旅客同时比较接驳成本。"),
    "life": ("生活权益", "寄件按实际重量、体积和地区计价。会员卡券先核对直充或兑换方式，电影票先选日期、影院和场次。"),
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
    "meituan-tuangou",
    "jd-mall-subsidy",
    "pdd-coupon-center",
    "fliggy-hotel",
)
SHOPPING_FALLBACK_ORDER = (
    "jd-mall-subsidy",
    "pdd-coupon-center",
    "meituan-shangou",
    "meituan-delivery",
    "eleme-delivery",
    "didi-ride",
)
HK_FALLBACK_ORDER = (
    "ctrip-hk-hotel",
    "klook-outbound-deals",
    "tongcheng-outbound-hotel",
    "airalo-hong-kong-esim",
    "kkday-outbound-tours",
    "ctrip-hk-ocean-park",
)
OUTBOUND_FALLBACK_ORDER = (
    "tongcheng-outbound-hotel",
    "klook-outbound-deals",
    "kkday-outbound-tours",
    "airalo-global-esim",
    "fliggy-visa",
    "qeeq-global-car",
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
        if (
            not source.get("url") or source.get("channel") != CHANNEL or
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
    if catalog["channel"] != CHANNEL:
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
        url = urlsplit(offer["active_url"])
        if (source.get("channel") != CHANNEL or source.get("url") != offer["active_url"] or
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
    scope = activity_scope(title, region, entry)
    keys = set(coupon_keys(entry, offers))
    primary = " ".join(map(str, (title, entry.get("consumeChannel") or "", entry.get("channel") or ""))).lower()
    tag_values = entry.get("tags") or entry.get("rawTags") or []
    tags = " ".join(map(str, tag_values)) if isinstance(tag_values, list) else str(tag_values)
    body = f'{entry.get("desc") or ""} {entry.get("pathDesc") or ""} {tags}'.lower()

    scored = []
    for offer in offers:
        explicit = bool(keys.intersection(offer.get("keys", [])))
        if not explicit and not scope_matches(scope, offer["region_scope"]):
            continue
        terms = [word.lower() for word in offer["match_keywords"]]
        direct = any(word in primary for word in terms)
        contextual = any(word in body for word in terms)
        if explicit or direct or contextual:
            scored.append((0 if explicit else (1 if direct else 2), offer))

    scored.sort(key=lambda item: item[0])
    chosen = []
    seen = set()
    for _, offer in scored:
        oid = offer["offer_id"]
        if oid not in seen:
            seen.add(oid)
            chosen.append(offer)
            if len(chosen) >= max_count:
                return chosen

    if len(chosen) < min_count:
        by_id = {offer["offer_id"]: offer for offer in offers}
        if scope == "hong-kong":
            fallback_ids = HK_FALLBACK_ORDER
        elif scope == "outbound":
            fallback_ids = OUTBOUND_FALLBACK_ORDER
        elif re.search(r"京东|拼多多|淘宝|天猫|网购|电商|购物|猫超|商超|超市", primary + " " + body):
            fallback_ids = SHOPPING_FALLBACK_ORDER
        else:
            fallback_ids = DOMESTIC_FALLBACK_ORDER
        target = max(min_count, min(5, max_count))
        for oid in fallback_ids:
            offer = by_id.get(oid)
            if offer and oid not in seen:
                seen.add(oid)
                chosen.append(offer)
                if len(chosen) >= target:
                    break

    return chosen[:max_count]


def render_activity_links(entry, offers):
    matches = match_offers(entry, offers)
    if not matches:
        return ""
    cards = "".join(
        f'<a class="jtk-coupon-item" href="/go/{escape(offer["offer_id"])}" {REL} target="_blank">'
        f'<span class="jtk-coupon-label">🎫 {escape(offer["title"])}</span>'
        '<span class="jtk-coupon-go" aria-hidden="true">去领券 ↗</span></a>'
        for offer in matches
    )
    return (
        '<aside class="jtk-partner-box" aria-label="相关领券">'
        '<div class="jtk-partner-head"><strong>🎁 热门叠加领券入口（先领券再支付享双重优惠）</strong>'
        f'<a class="jtk-partner-more" href="{CENTER}" target="_blank" rel="noopener noreferrer">全部领券 ↗</a></div>'
        f'<div class="jtk-coupon-grid">{cards}</div>'
        '<p class="jtk-partner-note">先领上方平台红包/优惠券，结账选择本活动对应银行卡或支付方式可享双重省钱（部分含推广合作，以收银台实际抵扣为准）。</p>'
        '</aside>'
    )


def coupon_center(offers):
    nav, sections = [], []
    for key, (heading, intro) in CATEGORIES.items():
        selected = [offer for offer in offers if offer["category"] == key and offer.get("featured")][:6]
        nav.append(f'<a href="#{key}">{heading}</a>')
        cards = []
        for offer in selected:
            data = (
                ("适合", offer["audience"]), ("优惠", offer["discount"]),
                ("使用规则", offer["coupon_rule_summary"]), ("叠券提示", offer["stacking"]),
                ("有效状态", f'可查 · 核验日期 {offer["checked"]}'),
            )
            info = "".join(f"<dt>{label}</dt><dd>{escape(value)}</dd>" for label in () for value in ())
            info = "".join(f"<dt>{label}</dt><dd>{escape(value)}</dd>" for label, value in data)
            cards.append(
                f'<article class="coupon-card"><h3>{escape(offer["title"])}</h3><dl>{info}</dl>'
                f'<a class="coupon-cta primary-btn" href="/go/{escape(offer["offer_id"])}" {REL} target="_blank">'
                f'查看{escape(offer["action"])}</a></article>'
            )
        content = f'<div class="coupon-grid">{"".join(cards)}</div>' if cards else '<p>暂无已核验的推广入口。</p>'
        sections.append(f'<section class="coupon-section" id="{key}"><h2>{heading}</h2><p>{intro}</p>{content}</section>')
    description = "按餐饮、打车、住宿、交通、港澳出境和生活权益整理领券入口。先查使用门槛、有效状态和支付优惠叠加条件，再决定下单。"
    return f'''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>领券中心｜外卖、打车、机酒及港澳出境优惠｜羊毛助手</title>
<meta name="description" content="{description}">
<link rel="canonical" href="https://bank.vooqqqm.com{CENTER}">
<link rel="icon" href="/assets/logo-lijianjin.png" type="image/png">
<link rel="stylesheet" href="/assets/styles.css?v=20261118-price1">
<link rel="stylesheet" href="/assets/theme.css?v=20261118-mobileopt2">
<link rel="stylesheet" href="/assets/coupon-center.css?v=20261225-site1">
</head>
<body class="coupon-page">
<header class="site-header">
  <div class="site-header-inner">
    <a class="site-brand" href="/">
      <span class="site-brand-mark" aria-hidden="true"><img src="/assets/logo-lijianjin.png" alt="" width="42" height="42"></span>
      <span class="site-brand-copy"><strong>羊毛助手·羊毛线报活动站</strong><small>银行优惠 / 微信立减金 / 信用卡返现</small></span>
    </a>
    <nav class="site-nav" aria-label="主导航">
      <a class="site-nav-link" href="/">首页</a>
      <a class="site-nav-link is-active" href="{CENTER}" aria-current="page">领券中心</a>
      <a class="site-nav-link" href="/activities/">活动总目录</a>
      <a class="site-nav-link" href="/activities/topics/">优惠专题</a>
      <a class="site-nav-link" href="/contact.html">联系方式</a>
    </nav>
  </div>
</header>
<main class="info-shell coupon-shell">
<section class="coupon-hero"><h1>领券中心</h1><p>{description}</p>
<p class="coupon-disclosure">通过推广链接完成符合条件的交易，本站可能获得佣金。实际券额、名额和库存以领券页为准。<a href="/disclaimer.html">合作披露</a></p></section>
<nav class="coupon-categories" aria-label="券品分类">{"".join(nav)}</nav>
{"".join(sections)}
</main>
<footer class="site-footer"><div class="site-footer-inner coupon-footer-links"><a href="/">羊毛助手·羊毛线报活动站</a><a href="/disclaimer.html">合作披露</a><a href="/contact.html">反馈无效券或错误条件</a></div></footer>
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
        routes[offer["offer_id"]] = route
        public.append({
            **{k: offer[k] for k in ("offer_id", "title", "match_keywords", "region_scope")},
            "keys": offer.get("keys", []),
            "expires": route["expires"],
            "generic_fallback": offer.get("generic_fallback", False),
        })
    extend_evergreen_routes(root, routes)
    (root / "assets/cps-routes.json").write_text(json.dumps({"routes": routes}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (root / "assets/cps-catalog.js").write_text(
        "window.CPS_OFFERS = " + json.dumps(public, ensure_ascii=False, indent=2) + ";\n", encoding="utf-8")
    (root / CENTER.lstrip("/")).write_text(coupon_center(offers), encoding="utf-8")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", type=date.fromisoformat, required=True)
    generate(parser.parse_args().as_of)
