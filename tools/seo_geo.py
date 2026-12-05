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
    "travel-sg-overseas": ("订房、新加坡及境外刷卡", ("travel-card-offers", "sg-banks", "hk-overseas"), r"Agoda|Trip\.com|新加坡|境外|海外"),
    "payment-limits": ("银行卡限额与付款失败", ("payment-limits",), None),
    "utility-bills": ("水电燃气及生活缴费", ("utility-bills",), r"水费|电费|燃气|缴费|网上国网"),
    "wechat-alipay": ("微信立减金和支付宝优惠", ("wechat-pay", "alipay", "alipay-rules"), r"微信|支付宝|网商银行"),
    "unionpay-banks": ("云闪付及银行优惠", ("unionpay", "icbc", "abc", "ccb", "boc", "psbc", "bocom"), r"云闪付|银联|工商银行|农业银行|建设银行|中国银行|邮储银行|交通银行"),
}

TITLES = {
    "dining-vouchers": ("2026各地餐饮消费券怎么领：美团云闪付满减｜羊毛助手", "汇总2026年12月全国各地政府餐饮消费券发放时间、云闪付到店满减、美团与抖音团购银行卡立减领取入口，附抢券时段、实付门槛与退券规则。"),
    "alipay": ("2026年12月支付宝银行卡立减与红包领取｜羊毛助手", "汇总2026年12月最新支付宝绑卡立减、支付红包、百次立减与网商银行福利金领取入口，按发卡银行核对资格、限次与截止日期。"),
    "unionpay": ("2026年12月云闪付满减与地方消费券入口｜羊毛助手", "汇总2026年12月最新云闪付银行卡满减、银联62二维码立减、政府消费券与生活缴费优惠，核对适用卡种、城市、领券时间与剩余名额。"),
    "cmb": ("2026招商银行优惠：掌上生活立减金与返现｜羊毛助手", "汇总2026年12月招商银行信用卡与储蓄卡最新优惠，涵盖掌上生活饭票影票满减、微信立减金、美团京东支付立减及境外返现领取入口。"),
    "icbc": ("2026工商银行优惠：微信立减金与爱购满减｜羊毛助手", "汇总2026年12月中国工商银行信用卡与借记卡最新优惠，涵盖工银e生活爱购满减、微信立减金、云闪付满减及境外消费返现规则。"),
    "wechat-pay": ("2026年12月微信立减金领取与银行卡满减｜羊毛助手", "按银行汇总2026年12月最新微信立减金领取入口、微信支付银行卡满减与水电燃气缴费优惠，核对适用储蓄卡/信用卡与截止日期。"),
    "abc": ("2026农业银行优惠：掌银立减金与支付满减｜羊毛助手", "汇总2026年12月中国农业银行掌银浓情相伴、微信立减金、支付宝与拼多多美团快捷支付满减优惠，核对领取方式、限次与有效期。"),
    "payment-limits": ("六大行微信支付宝拼多多支付限额与风控解封｜羊毛助手", "速查工行、农行、中行、建行、交行、邮储及招行在微信、支付宝、拼多多、抖音、美团、京东的快捷支付限额表、调额路径与风控自助解封方法。"),
    "hk-credit-card-rewards": ("2026香港信用卡回贈比較：網購餐飲海外簽賬｜羊毛助手", "按簽賬場景比較香港熱門信用卡（中銀 Chill Card、信銀 Motion 6%、HSBC Red 4%、AEON、建行 eye）回贈上限、門檻與外幣手續費。"),
    "travel-card-offers": ("Agoda 88折與Trip.com信用卡訂房優惠｜羊毛助手", "匯總 2026 最新 Agoda Mastercard 88 折、Trip.com HSBC 滙豐與香港及內地信用卡訂房機票優惠碼，核對指定專屬入口與截止日期。"),
    "overseas-deals": ("2026出境游刷卡返现汇总：港澳日韩新免税｜羊毛助手", "按目的地与消费场景汇总2026最新港澳、日本、韩国、新加坡、欧美出境游刷卡返现、银联优计划与免税店满减活动。"),
    "boc": ("2026中国银行立减金在哪里领：微信与中行优惠｜羊毛助手", "解答中国银行立减金在哪里领，汇总2026年12月中行储蓄卡与信用卡微信立减金、福仔云游记、12306与境外返现最新入口。"),
    "ccb": ("2026建设银行优惠：建行生活与天天减立减金｜羊毛助手", "解答建设银行天天减奖励怎么领，汇总2026年12月建行生活消费券、水电燃气缴费立减、龙卡信用卡与数币红包优惠。"),
    "red-packet": ("2026数币红包、消费券与有奖发票领取汇总｜羊毛助手", "汇总2026年12月各地政府消费券、数字人民币月享节红包、许昌/洛阳等城市有奖发票活动及云闪付彩云美物优惠领取入口。"),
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


def llms_index(entries, as_of):
    lines = [
        "# 羊毛助手｜银行卡与支付优惠",
        f"公开活动快照日期：{as_of}。有效活动：{len(entries)} 条。优惠资格、名额及截止时间以主办方为准。",
        "",
    ]
    lines.extend(f"- [{label}]({SITE}/llms/{slug}.txt)" for slug, (label, _, _) in SHARDS.items())
    lines.extend([
        f"- [旅行订房专题]({SITE}{topic_link('travel-card-offers')})",
        f"- [黑五资料专题]({SITE}{topic_link('black-friday-2026')})",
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
    guides = f"订房指南 {SITE}{topic_link('travel-card-offers')} · 黑五专题 {SITE}{topic_link('black-friday-2026')}\n"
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

    def render_row(entry, index):
        from_text = format_row_date(entry.get("validFrom"))
        to_text = format_row_date(entry.get("validTo"))
        date_range = f"{from_text or '--'} 至 {to_text or '--'}" if from_text or to_text else "长期有效"
        raw_meta = [
            entry.get("bankName") or "银行活动",
            date_range,
            entry.get("channel") or entry.get("consumeChannel"),
            entry.get("region"),
        ]
        meta_parts = []
        for value in raw_meta:
            if value and value not in meta_parts:
                meta_parts.append(value)
        credit_text = (entry.get("cardType") or "") + (entry.get("title") or "")
        credit_tag = '<span class="radar-tag is-credit">信用卡</span>' if "信用卡" in credit_text else ""
        return (
            f'<a class="radar-row" href="/activities/{entry["id"]}.html" data-id="{entry["id"]}">\n'
            '  <span class="radar-rank"><i class="radar-status-dot" aria-hidden="true"></i>'
            f'<span class="radar-num">{index}</span></span>\n'
            '  <div class="radar-row-body">\n'
            f'    <div class="radar-row-line1"><span class="radar-row-title">{escape(entry["title"])}</span>{credit_tag}</div>\n'
            f'    <div class="radar-row-meta">{escape(" · ".join(meta_parts))}</div>\n'
            '  </div>\n'
            '  <div class="radar-row-side"><span class="radar-row-jump" aria-hidden="true">↗</span></div>\n'
            '</a>'
        )

    recent_entries = sorted(entries, key=lambda entry: int(entry["id"]), reverse=True)[:24]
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
    paths = [*core, activity / "index.html", *sorted(p for p in (activity / "topics").glob("*.html") if not p.name.startswith("._")),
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
        elif path.stem in ("travel-card-offers", "black-friday-2026"):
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
