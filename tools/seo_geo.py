"""SEO surfaces shared by the static site generator and its checks."""
from html import escape
import re
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

SITE = "https://bank.vooqqqm.com"
TOPICS = "/activities/topics/"
NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
SHARDS = {
    "hk-cards": ("香港信用卡回贈與積分", ("hk-credit-card-rewards", "boc-chill-card", "aeon-card", "citic-motion"), r"香港|Chill Card|AEON|Motion"),
    "travel-sg-overseas": ("订房、港澳地铁酒店及境外刷卡", ("travel-card-offers", "hk-hotels", "hk-mtr", "sg-banks", "hk-overseas"), r"Agoda|Trip\.com|新加坡|境外|海外|香港酒店|澳门酒店|八达通"),
    "payment-limits": ("银行卡限额与付款失败", ("payment-limits",), None),
    "utility-bills": ("水电燃气及生活缴费", ("utility-bills",), r"水费|电费|燃气|缴费|网上国网"),
    "wechat-alipay": ("微信立减金和支付宝优惠", ("wechat-pay", "alipay", "alipay-rules"), r"微信|支付宝|网商银行"),
    "unionpay-banks": ("云闪付、银行及城市地铁打车优惠", ("unionpay", "shanghai-metro", "shanghai-taxi", "guangzhou-metro", "shenzhen-transit", "beijing-transit", "icbc", "abc", "ccb", "boc", "psbc", "bocom"), r"云闪付|银联|工商银行|农业银行|建设银行|中国银行|邮储银行|交通银行"),
}

TITLES = {
    "dining-vouchers": ("2026各地餐饮消费券怎么领：美团云闪付满减｜羊毛助手", "汇总2026年12月全国各地政府餐饮消费券发放时间、云闪付到店满减、美团与抖音团购银行卡立减领取入口，附抢券时段、实付门槛与退券规则。"),
    "alipay": ("2026年12月支付宝银行卡立减与红包领取｜羊毛助手", "汇总2026年12月最新支付宝绑卡立减、支付红包、百次立减与网商银行福利金领取入口，按发卡银行核对资格、限次与截止日期。"),
    "unionpay": ("2026年12月云闪付满减与地方消费券入口｜羊毛助手", "汇总2026年12月最新云闪付银行卡满减、银联62二维码立减、政府消费券与生活缴费优惠，核对适用卡种、城市、领券时间与剩余名额。"),
    "cmb": ("2026招商银行优惠：掌上生活立减金与返现｜羊毛助手", "汇总2026年12月招商银行信用卡与储蓄卡最新优惠，涵盖掌上生活饭票影票满减、微信立减金、美团京东支付立减及境外返现领取入口。"),
    "icbc": ("2026工商银行优惠：微信立减金与爱购满减｜羊毛助手", "汇总2026年12月中国工商银行信用卡与借记卡最新优惠，涵盖工银e生活爱购满减、微信立减金、云闪付满减及境外消费返现规则。"),
    "wechat-pay": ("银行卡立减活动汇总：微信立减金怎么领、哪些卡能用｜羊毛助手", "查微信支付有哪些银行卡立减活动，先看发卡银行和适用卡种，再核对满减门槛、领取步骤和截止日期。首绑、领券和付款直接立减的要求各有不同。"),
    "abc": ("2026农业银行优惠：掌银立减金与支付满减｜羊毛助手", "汇总2026年12月中国农业银行掌银浓情相伴、微信立减金、支付宝与拼多多美团快捷支付满减优惠，核对领取方式、限次与有效期。"),
    "payment-limits": ("收款与支付限额查询：六大行微信支付宝拼多多解封｜羊毛助手", "微信与支付宝个人收款限额查询、收款上限（零钱年20万额度）查看入口，并速查工农中建交邮招在微信、支付宝、拼多多、抖音、美团、京东的支付限额表与风控自助解封。"),
    "hk-credit-card-rewards": ("2026香港信用卡回贈比較：Chill Card/Motion/eye/Red｜羊毛助手", "2026年12月香港信用卡回贈實測比較：中銀 Chill Card 10%、信銀國際 Motion 6%、建行(亞洲) eye 5X、HSBC Red Apple Pay 4%、AEON 積分與 Mastercard 1% 海外回贈（mc1percentrebate）上限門檻。"),
    "travel-card-offers": ("Trip.com HSBC優惠碼與Agoda 88折/WeWa訂房｜羊毛助手", "2026年12月最新 Trip.com HSBC 滙豐信用卡優惠碼（含 EveryMile、Premier、HSBC26H/機票滿減碼）、Agoda Mastercard 88 折與安信 WeWa 86 折專屬訂房入口及截止日期。"),
    "overseas-deals": ("2026出境游刷卡返现汇总：港澳日韩新免税｜羊毛助手", "按目的地与消费场景汇总2026最新港澳、日本、韩国、新加坡、欧美出境游刷卡返现、银联优计划与免税店满减活动。"),
    "boc": ("中国银行立减金在哪里领？2026年12月中行微信立减金｜羊毛助手", "一步解答中国银行立减金在哪里领：汇总2026年12月中行手机银行月月领、福仔云游记、微信首绑10元立减金、BoC Pay 12306与信用卡返现最新直达路径。"),
    "ccb": ("建设银行天天减奖励怎么领？2026年12月建行生活立减金｜羊毛助手", "详解建设银行天天减奖励怎么领与惠省钱0.99元购微信立减金入口，汇总2026年12月建行生活消费券、水电燃气缴费满减及龙卡信用卡返现活动。"),
    "red-packet": ("2026年12月彩云美物优惠、有奖发票与数币红包领取｜羊毛助手", "实时汇总云闪付彩云美物优惠券、许昌与洛阳有奖发票抽奖入口、数字人民币月享节红包及全国各地政府消费券申领时间与门槛。"),
    "travel-fuel": ("2026加油充电优惠、12306高铁与彩云加油券｜羊毛助手", "汇总2026年12月中石化中石油加油满减、云南彩云加油券领取方式、新能源充电桩立减、12306买火车票与地铁公交一分钱优惠。"),
}


def topic_link(slug):
    return f"{TOPICS}{slug}.html"


def activity_line(entry):
    url = f'{SITE}/activities/{entry["id"]}.html'
    fields = [
        entry["seo"]["search_title"], entry["bankName"], entry["seo"]["discount_phrase"],
        entry["region"] or "以官方规则为准", f'{entry["validFrom"]} 至 {entry["validTo"]}',
        entry["seo"]["card_label"],
    ]
    return f'{" ｜ ".join(fields)} ｜ 详情、参与入口与限制 [查看]({url})\n'


GEO_ENTRYPOINTS = (
    ("2027春节国内酒店预订", "/activities/topics/cn-hotels-2027.html"),
    ("2027春节出境酒店预订", "/activities/topics/overseas-hotels-2027.html"),
    ("2027春節港澳居民北上", "/activities/topics/hk-mo-northbound-cny-2027.html"),
    ("2027 Chinese New Year in China", "/activities/topics/china-cny-inbound-hotels-2027.html"),
    ("领券中心", "/coupons.html"),
)


def llms_index(entries, as_of):
    lines = [
        "# 羊毛助手｜银行卡与支付优惠",
        f"公开活动快照日期：{as_of}。有效活动：{len(entries)} 条。优惠资格、名额及截止时间以主办方为准。",
        "",
    ]
    lines.extend(f"- [{label}]({SITE}/llms/{slug}.txt)" for slug, (label, _, _) in SHARDS.items())
    lines.extend(f"- [{label}]({SITE}{path})" for label, path in GEO_ENTRYPOINTS)
    lines.extend([
        f"- [旅行订房专题]({SITE}{topic_link('travel-card-offers')})",
        f"- [全部有效活动]({SITE}/llms-full.txt)",
        f"- [JSON Feed]({SITE}/activities/feed.json)",
        "",
        "筛选深链模板 https://bank.vooqqqm.com/?bank={银行}&region={省份}&channel={支付方式}",
        "可按城市、银行或付款渠道打开网站筛选；实时剩余名额以官方入口显示为准。",
    ])
    return "\n".join(lines) + "\n"


def write_llms(root, entries, as_of):
    folder = root / "llms"
    folder.mkdir(exist_ok=True)
    for slug, (label, topics, pattern) in SHARDS.items():
        text = f"# {label}\n\n活动快照日期：{as_of}。\n\n"
        text += "".join(f"- 主题指南 {SITE}{topic_link(topic)}\n" for topic in topics)
        text += "\n"
        size = len(text.encode())
        if pattern:
            for entry in entries:
                classification = " ".join(entry[key] for key in ("title", "desc", "bankName", "region", "channel"))
                if not re.search(pattern, classification, re.I):
                    continue
                line = activity_line(entry)
                length = len(line.encode())
                if size + length > 150_000:
                    break
                text += line
                size += length
        if slug == "payment-limits":
            text += (
                "先按收银台提示判断是额度、账户类型或身份核验，再按银行和付款渠道核对。\n"
                f"- [六家银行核对入口]({SITE}{topic_link('payment-limits')}#bank-limit-lookup)\n"
                f"- [支付失败提示排查]({SITE}{topic_link('payment-limits')}#payment-message)\n"
            )
        (folder / f"{slug}.txt").write_text(text.rstrip() + "\n")


def llms_full(entries, as_of):
    guides = f"订房指南 {SITE}{topic_link('travel-card-offers')}\n"
    guides += "".join(f"{label} {SITE}{path}\n" for label, path in GEO_ENTRYPOINTS)
    return f"# 全部有效活动\n\n活动快照日期：{as_of} · {len(entries)} 条\n{guides}\n" + "".join(map(activity_line, entries))


def prerender_home(path, entries):
    current_year = str(entries[0].get("validFrom") or "")[:4] if entries else ""
    current_year = current_year if re.fullmatch(r"\d{4}", current_year) else "2026"

    def format_row_date(value):
        match = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", str(value or ""))
        if not match:
            return ""
        year, month, day = match.groups()
        return f"{month}-{day}" if year == current_year else f"{year}-{month}-{day}"

    def clean_num(val):
        raw = str(val or "").strip().replace(",", "")
        if not re.fullmatch(r"\d+(?:\.\d+)?", raw):
            return ""
        num = float(raw)
        if num <= 0:
            return ""
        return str(int(num)) if num == int(num) else f"{num:.2f}".rstrip("0").rstrip(".")

    def extract_coupon_stub(entry):
        title_raw = str(entry.get("title") or "")
        after_dot = title_raw.split("·", 1)[1] if "·" in title_raw else title_raw
        d_amt = clean_num(entry.get("discountAmount"))
        d_min = clean_num(entry.get("discountMin"))
        d_max = clean_num(entry.get("discountMax"))
        m_amt = clean_num(entry.get("minAmount"))

        if d_amt:
            sub = f"满{m_amt}元可用" if m_amt else "官方渠道"
            return {"prefix": "减", "num": d_amt, "unit": "元", "sub": sub}
        if d_max:
            sub = f"满{m_amt}元可用" if m_amt else "随机立减"
            return {"prefix": "至高", "num": d_max, "unit": "元", "sub": sub}

        for src in (after_dot, title_raw):
            m = re.search(r"满(\d+(?:\.\d+)?[万千百]?)元?(?:立减|减|返|赠)(至高|最高)?(\d+(?:\.\d+)?)元?", src)
            if m and float(m.group(3)) > 0:
                th, hi, amt = m.group(1), m.group(2), m.group(3)
                prefix = "至高" if hi else ("返" if "返" in m.group(0) else "减")
                return {"prefix": prefix, "num": amt, "unit": "元", "sub": f"满{th}元可用"}

            m = re.search(r"满(\d+(?:\.\d+)?[万千百]?)元?享(\d+(?:\.\d+)?)%\s*(补贴|返现|回赠|立减)?", src)
            if m and float(m.group(2)) > 0:
                return {"prefix": m.group(3) or "立减", "num": f"{m.group(2)}%", "unit": "", "sub": f"满{m.group(1)}元可用"}

            m = re.search(r"抽\d+(?:\.\d+)?至(\d+(?:\.\d+)?)元", src)
            if m and float(m.group(1)) > 0 and not re.search(r"体验金|模拟金", src):
                return {"prefix": "至高", "num": m.group(1), "unit": "元", "sub": "随机立减"}

            m = re.search(r"(随机减至|抽最高|至高减|最高减|立减|减|返|领|赠)(\d+(?:\.\d+)?)元(?!体验金|模拟金)", src)
            if m and float(m.group(2)) > 0 and not re.search(r"体验金|模拟金|积\d*分", src):
                act, amt = m.group(1), m.group(2)
                prefix = "至高" if ("高" in act or "至" in act) else ("领" if act == "领" else ("返" if act == "返" else "减"))
                sub = f"满{m_amt}元可用" if m_amt else ("随机立减" if "随机" in act else "官方渠道")
                return {"prefix": prefix, "num": amt, "unit": "元", "sub": sub}

            m = re.search(r"(?!0(?:\.0+)?元)(\d+(?:\.\d+)?)元(?:吃|购|享|抢|喝|看|特惠|套餐)", src)
            if m and float(m.group(1)) > 0:
                return {"prefix": "减", "num": m.group(1), "unit": "元", "sub": f"满{m_amt or m.group(1)}元可用"}

            m = re.search(r"(\d+(?:\.\d+)?)折(?:封顶(?:减)?(\d+(?:\.\d+)?)元?)?", src)
            if m and float(m.group(1)) > 0:
                sub = f"封顶{m.group(2)}元" if m.group(2) else (f"满{m_amt}元可用" if m_amt else "官方渠道")
                return {"prefix": "", "num": m.group(1), "unit": "折", "sub": sub}

            m = re.search(r"(最高减|立减|返现|返|补贴)?(\d+(?:\.\d+)?)%\s*(补贴|返现|回赠|立减)?", src)
            if m and (m.group(1) or m.group(3)) and float(m.group(2)) > 0:
                p = "最高减" if m.group(1) == "最高减" else (m.group(3) or m.group(1) or "优惠")
                return {"prefix": p, "num": f"{m.group(2)}%", "unit": "", "sub": f"满{m_amt}元可用" if m_amt else "官方渠道"}

        return {"text": "限时优惠", "sub": "官方渠道"}

    def render_stub_html(stub):
        if stub.get("num"):
            pre = f'<small>{escape(stub["prefix"])}</small>' if stub.get("prefix") else ""
            uni = f'<small>{escape(stub["unit"])}</small>' if stub.get("unit") else ""
            main = f'<span class="radar-stub-main">{pre}<b>{escape(stub["num"])}</b>{uni}</span>'
        else:
            main = f'<span class="radar-stub-main is-label"><strong>{escape(stub["text"])}</strong></span>'
        return f'<div class="radar-coupon-stub">{main}<span class="radar-stub-sub">{escape(stub["sub"])}</span></div>'

    def render_row(entry, index):
        from_text = format_row_date(entry.get("validFrom"))
        to_text = format_row_date(entry.get("validTo"))
        date_range = f"{from_text or '--'} 至 {to_text or '--'}" if from_text or to_text else "长期有效"
        bank_label = entry.get("bankName") or "银行活动"
        chan_label = entry.get("channel") or entry.get("consumeChannel") or ""
        region_label = entry.get("region") or ""
        meta_spans = [f'<span class="radar-meta-bank">{escape(bank_label)}</span>']
        seen_meta = {bank_label}
        if chan_label and chan_label not in seen_meta:
            seen_meta.add(chan_label)
            meta_spans.append(f'<span class="radar-meta-chan">{escape(chan_label)}</span>')
        if region_label and region_label not in seen_meta:
            seen_meta.add(region_label)
            meta_spans.append(f'<span class="radar-meta-region">{escape(region_label)}</span>')
        if date_range and date_range not in seen_meta:
            meta_spans.append(f'<span class="radar-meta-date">{escape(date_range)}</span>')
        meta_html = ' <span class="radar-meta-dot" aria-hidden="true">·</span> '.join(meta_spans)

        credit_text = (entry.get("cardType") or "") + (entry.get("title") or "")
        is_credit = bool(entry.get("isCredit")) or ("信用卡" in credit_text)
        credit_tag = '<span class="radar-tag is-credit">信用卡</span>' if is_credit else ""
        stub_html = render_stub_html(extract_coupon_stub(entry))
        rank_tier = f" is-top{index}" if index <= 3 else ""
        return (
            f'<a class="radar-row" href="/activities/{entry["id"]}.html" data-id="{entry["id"]}">\n'
            f'  <span class="radar-rank"><i class="radar-status-dot" aria-hidden="true"></i>'
            f'<span class="radar-num{rank_tier}">{index}</span></span>\n'
            '  <div class="radar-row-body">\n'
            f'    <div class="radar-row-line1"><span class="radar-row-title">{escape(entry["title"])}</span>{credit_tag}</div>\n'
            f'    <div class="radar-row-meta">{meta_html}</div>\n'
            '  </div>\n'
            f'  <div class="radar-row-side">{stub_html}</div>\n'
            '</a>'
        )

    def normalize_added_ts(value):
        text = str(value or "").strip().replace("/", "-").replace("T", " ")
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
            return text + " 00:00:00"
        return text[:19] if re.match(r"^\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}", text) else text

    def added_sort_key(entry):
        raw_id = str(entry.get("id") or "0")
        auto_id = int(raw_id) if raw_id.isdigit() and len(raw_id) <= 10 else 0
        created_ts = normalize_added_ts(entry.get("createdAtRaw") or entry.get("datePublished"))
        return (created_ts, auto_id, raw_id)

    recent_entries = sorted(entries, key=added_sort_key, reverse=True)[:24]
    cards = "\n".join(render_row(entry, index) for index, entry in enumerate(recent_entries, 1))
    start, end = "<!-- seo-home-start -->", "<!-- seo-home-end -->"
    block = f"""{start}
          <div class="radar-list">{cards}</div>
          {end}"""
    html, count = re.subn(re.escape(start) + r".*?" + re.escape(end), lambda _: block, path.read_text(), flags=re.S)
    if count != 1:
        raise ValueError("Homepage SEO block must have exactly one marker pair.")
    path.write_text(html)


def sitemap_xml(root, entries):
    sitemap = ET.Element("urlset", xmlns=NS[1:-1])
    core = sorted(p for p in root.glob("*.html") if not p.name.startswith("._"))
    activity = root / "activities"
    paths = [*core, activity / "index.html", *sorted(activity.glob("page-[0-9]*.html")), *sorted(p for p in (activity / "topics").glob("*.html") if not p.name.startswith("._")),
             *(activity / f"{activity_id}.html" for activity_id in sorted(entries, key=int))]
    for path in paths:
        html = path.read_text()
        suffix = "/" + path.relative_to(root).as_posix()
        url = SITE + suffix.removesuffix("index.html") if path.name == "index.html" else SITE + suffix
        canonical = re.findall(r'<link\b[^>]*rel="canonical"[^>]*href="([^"]+)"', html, re.I)
        if canonical != [url] or re.search(r'<meta\b[^>]*name="robots"[^>]*content="[^"]*noindex', html, re.I):
            continue
        node = ET.SubElement(sitemap, "url")
        ET.SubElement(node, "loc").text = url
        if path.stem.isdigit():
            ET.SubElement(node, "lastmod").text = entries[path.stem]["lastmod"]
        elif path.stem in {"travel-card-offers", "cn-hotels-2027", "overseas-hotels-2027", "hk-mo-northbound-cny-2027", "china-cny-inbound-hotels-2027"}:
            # These hand-maintained topics carry an editorial date in their visible copy.
            date_match = re.search(r'<time datetime="(\d{4}-\d{2}-\d{2})">', html)
            if date_match:
                ET.SubElement(node, "lastmod").text = date_match[1]
    ET.indent(sitemap)
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(sitemap, encoding="unicode") + "\n"


def revise_metadata(html, title, description, lang=None):
    html = re.sub(r"<title>.*?</title>", lambda _: f"<title>{escape(title)}</title>", html, count=1, flags=re.S)
    for key, value in (("description", description), ("og:description", description),
                       ("twitter:description", description), ("og:title", title), ("twitter:title", title)):
        html = re.sub(r'(<meta (?:name|property)="' + re.escape(key) + r'" content=")[^"]*',
                      lambda m: m[1] + escape(value), html)
    if lang:
        html = re.sub(r'<html lang="[^"]+"', f'<html lang="{lang}"', html, count=1)
        html = re.sub(r'("inLanguage"\s*:\s*")zh-CN"', lambda m: m[1] + lang + '"', html)
        html = html.replace('content="zh_CN"', 'content="zh_HK"')
    return html
