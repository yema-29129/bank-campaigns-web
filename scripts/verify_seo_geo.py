#!/usr/bin/env python3
"""Validate the generated site, with optional full builds of the companion sites."""
import argparse
from collections import Counter
from datetime import date
from html import unescape
from html.parser import HTMLParser
import json
from math import ceil
from pathlib import Path
import re
import subprocess
import unicodedata
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://bank.vooqqqm.com"
OLD = re.compile(r"detail\.html\?id=|/det[\"']\s*\+\s*[\"']ail\.html\?id=")
ARCHIVE = "/activities/archive.html"
SHARDS = {"hk-cards", "travel-sg-overseas", "payment-limits", "utility-bills", "wechat-alipay", "unionpay-banks"}
TOP_TEN = ("activities/", *(
    f"activities/topics/{slug}.html" for slug in
    ("dining-vouchers", "alipay", "unionpay", "cmb", "icbc", "wechat-pay", "abc", "payment-limits")
))
HK = {"hk-credit-card-rewards", "boc-chill-card", "aeon-card", "citic-motion", "hk-mo-northbound-cny-2027"}
EN = {"china-cny-inbound-hotels-2027"}
GUIDES = HK | {
    "cn-hotels-2027", "overseas-hotels-2027", "china-cny-inbound-hotels-2027",
    "overseas-deals", "travel-card-offers", "hk-overseas", "sg-banks", "utility-bills", "alipay-rules",
    "shanghai-metro", "shanghai-taxi", "guangzhou-metro", "shenzhen-transit", "beijing-transit", "hk-mtr", "hk-hotels",
}


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.links = []
        self.canonicals = []
        self.robots = ""
        self.lang = ""
        self.h1_count = 0
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        rel = (attrs.get("rel") or "").lower().split()
        if tag == "link" and "canonical" in rel:
            self.canonicals.append(attrs.get("href", ""))
        if tag == "a":
            self.links.append((attrs.get("href", ""), rel))
        if tag == "meta" and attrs.get("name", "").lower() == "robots":
            self.robots = attrs.get("content", "").lower()
        if tag == "html":
            self.lang = attrs.get("lang", "")
        if tag == "h1":
            self.h1_count += 1


def local_path(url):
    path = urlsplit(url).path
    return ROOT / (path.lstrip("/") + ("index.html" if path.endswith("/") else ""))


def public_url(path):
    name = path.relative_to(ROOT).as_posix()
    return f"{SITE}/{name.removesuffix('index.html') if path.name == 'index.html' else name}"


def title_of(text):
    match = re.search(r"<title>(.*?)</title>", text, re.S)
    return unescape(match[1]) if match else ""


def external_links(roots):
    findings = []
    for name, root in roots:
        if root is None:
            continue
        if not root.is_dir():
            findings.append(f"{name} 完整构建目录不可用")
            continue
        site_script = root / "assets/site.js"
        if site_script.is_file():
            for index, line in enumerate(site_script.read_text().splitlines(), 1):
                if "bank.vooqqqm.com" in line and "nofollow" not in line:
                    findings.append(f"{name}/assets/site.js:{index} → 共享脚本注入的活动站链接")
        files = [p for p in root.rglob("*.html") if not p.name.startswith("._") and ".git" not in p.parts and "node_modules" not in p.parts]
        if not files:
            findings.append(f"{name} 目录中没有 HTML")
            continue
        for file in files:
            segments = file.relative_to(root).parts
            page = Page(file.read_text(encoding="utf-8"))
            if name == "calcwisehub.com" and (page.lang.lower().startswith("zh") or segments[0] in ("zh", "zh-cn", "zh-hk", "zh-tw")):
                continue
            for link, rel in page.links:
                if urlsplit(link).hostname == "bank.vooqqqm.com" and "nofollow" not in rel:
                    findings.append(f"{name}/{file.relative_to(root)} → {link}")
    return findings


def root_site_links(root):
    if root is None:
        return []
    findings = []
    for path in root.rglob("*.html"):
        if path.name.startswith("._"):
            continue
        html = path.read_text()
        count = sum(urlsplit(href).hostname == "bank.vooqqqm.com" for href, _ in Page(html).links)
        if not count:
            continue
        nav = re.search(r'<nav\b[^>]*id="mainNav"[^>]*>.*?</nav>', html, re.S)
        destinations = [href for href, _ in Page(nav[0]).links if urlsplit(href).hostname == "bank.vooqqqm.com"] if nav else []
        if count != 1 or destinations != [SITE + "/"]:
            findings.append(f"vooqqqm.com/{path.relative_to(root)} → 活动站入口超出主导航")
    return findings


def normalize_query(query):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", query).casefold())


def verify(args):
    activities = ROOT / "activities"
    html_paths = sorted(p for p in ROOT.glob("*.html") if not p.name.startswith("._")) + sorted(p for p in activities.rglob("*.html") if not p.name.startswith("._"))
    texts = {path: path.read_text(encoding="utf-8") for path in html_paths}
    pages = {path: Page(text) for path, text in texts.items()}
    feed = json.loads((activities / "feed.json").read_text())
    as_of = date.fromisoformat(feed["generatedAt"])
    current_ids = {str(row["id"]) for row in feed["activities"]}
    rss = ROOT / "rss.xml"
    sitemap = ROOT / "sitemap.xml"
    llms = ROOT / "llms.txt"
    full = ROOT / "llms-full.txt"
    shards = sorted(p for p in (ROOT / "llms").glob("*.txt") if not p.name.startswith("._"))
    checks = []

    def check(name, issues):
        issues = list(issues)
        checks.append(not issues)
        print(f"{'PASS' if not issues else 'FAIL'} {len(checks):02d} {name}" +
              (f" · {len(issues)} 项" if issues else ""))
        for issue in issues[:8]:
            print("   ", issue)

    legacy = texts[ROOT / "detail.html"]
    route_test = subprocess.run(["node", str(ROOT / "scripts/verify-seo-runtime.mjs")], capture_output=True, text=True)
    js_assets = [p for p in ROOT.glob("assets/*.js") if not p.name.startswith("._")]
    references = [p.relative_to(ROOT) for p in [*texts, *js_assets, rss, sitemap, llms, full, *shards]
                  if OLD.search(texts[p] if p in texts else p.read_text())]
    if pages[ROOT / "detail.html"].robots != "noindex,follow" or "location.replace" not in legacy:
        references.append("旧详情页缺少 noindex 或跳转")
    check("旧详情路由与全站引用", references + ([route_test.stderr] if route_test.returncode else []))

    locations = [node.text for node in ET.parse(sitemap).findall(".//{*}loc")]
    issues = [url for url in locations if not url or urlsplit(url).netloc != "bank.vooqqqm.com"
              or (page := pages.get(local_path(url))) is None or "noindex" in page.robots
              or page.canonicals != [url] or urlsplit(url).query]
    issues.extend(url for url, count in Counter(locations).items() if count > 1)
    check("Sitemap 仅收录可索引规范地址", issues or ([] if locations else ["Sitemap 为空"]))

    verification_pages = {"baidu_verify_codeva-mt396ue1e6.html"}
    check("可索引页面 canonical 唯一且无查询参数", (
        path.relative_to(ROOT) for path, page in pages.items()
        if "noindex" not in page.robots and path.name not in verification_pages
        and page.canonicals != [public_url(path)]
    ))

    keyword_map = json.loads((ROOT / "config/keyword-map.json").read_text())
    query_counts = Counter()
    mapped = set()
    issues = []
    for group in keyword_map.values():
        for path, queries in group.items():
            if path in mapped or local_path(path) not in texts or not queries:
                issues.append(path)
            mapped.add(path)
            query_counts.update(normalize_query(query) for query in queries)
    issues.extend(query for query, count in query_counts.items() if not query or count != 1)
    for slug in GUIDES:
        path = activities / "topics" / f"{slug}.html"
        if path not in pages or pages[path].lang != ("zh-HK" if slug in HK else "en" if slug in EN else "zh-CN"):
            issues.append(slug)
    check("关键词唯一映射与专题语种", issues)

    details = {path: text for path, text in texts.items() if path.parent == activities and path.stem.isdigit()}
    lengths = sorted(len(title_of(text)) for text in details.values())
    issues = [path.name for path, text in details.items()
              if not title_of(text) or re.search(r"[:：]{2}|【官方公开规则核验】", title_of(text))
              or re.search(r'<meta name="description" content="[^"]*【官方公开规则核验】', text)]
    if not lengths or lengths[ceil(len(lengths) * 0.95) - 1] > 44:
        issues.append("详情标题 P95 超过 44 字")
    for path in TOP_TEN:
        text = texts.get(local_path("/" + path), "")
        if not 0 < len(title_of(text)) <= 32 or 'name="description"' not in text:
            issues.append(path)
    check("详情标题长度、描述与重点页", issues)

    home = texts[ROOT / "index.html"]
    static_block = re.search(r"<!-- seo-home-start -->(.*?)<!-- seo-home-end -->", home, re.S)
    static_html = static_block[1] if static_block else ""
    ordered_static_ids = re.findall(r'href="/activities/(\d+)\.html"', static_html)
    static_ids = set(ordered_static_ids)
    pub_by_id = {str(row["id"]): str(row.get("datePublished") or "") for row in feed["activities"]}
    max_pub_date = max(pub_by_id.values(), default="")
    top_static_fresh = bool(ordered_static_ids) and pub_by_id.get(ordered_static_ids[0], "") == max_pub_date
    check("首页预渲染与参数筛选", [
        *([] if 20 <= len(static_ids) <= 30 and static_ids <= current_ids else ["首页有效活动链接数量不在 20–30"]),
        *([] if top_static_fresh else ["首页预渲染首条并非最新添加活动"]),
        *([] if 'class="state-card"' not in static_html else ["首页预渲染列表混入 state-card"]),
        *([] if len(re.findall(r'class="radar-rank"', static_html)) == len(static_ids) else ["首页预渲染行缺少 radar-rank"]),
        *([] if len(re.findall(r'class="radar-row-body"', static_html)) == len(static_ids) else ["首页预渲染行缺少 radar-row-body"]),
        *([] if len(re.findall(r'class="radar-row-side"', static_html)) == len(static_ids) else ["首页预渲染行缺少 radar-row-side"]),
        *([] if "正在加载活动数据" not in home else ["首页存在空加载占位"]),
        *([] if not route_test.returncode else ["链接运行测试失败"]),
    ])

    issues = [row["id"] for row in feed["activities"]
              if row["status"] != "current" or not date.fromisoformat(row["validFrom"]) <= as_of <= date.fromisoformat(row["validTo"])]
    if {p.stem for p in shards} != SHARDS:
        issues.append("语料分片文件名不完整")
    for path in [full, *shards]:
        ids = set(re.findall(r"https://bank\.vooqqqm\.com/activities/(\d+)\.html", path.read_text()))
        if not ids <= current_ids or (path == full and ids != current_ids):
            issues.append(f"{path.name} 活动集合不正确")
        if path in shards and path.stat().st_size > 150_000:
            issues.append(f"{path.name} 超过 150 KB")
    if "/?bank={银行}&region={省份}&channel={支付方式}" not in llms.read_text():
        issues.append("缺少筛选链接模板")
    robots = (ROOT / "robots.txt").read_text()
    issues.extend(bot for bot in ("Googlebot", "Bingbot", "OAI-SearchBot", "ChatGPT-User", "PerplexityBot",
                  "Perplexity-User", "Claude-SearchBot", "Claude-User", "DeepSeekBot", "Baiduspider", "Bytespider")
                  if f"User-agent: {bot}\nAllow: /" not in robots)
    check("AI 分片、活动时效与搜索爬虫", issues)

    issues = []
    for path, text in details.items():
        if "noindex" in pages[path].robots:
            continue
        graph = [node for raw in re.findall(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)
                 for node in json.loads(raw).get("@graph", [])]
        schema = next((node for node in graph if node["@type"] == "FAQPage"), {})
        visible = [(unescape(q), unescape(a)) for q, a in re.findall(
            r'<div class="seo-faq-item">\s*<h3>(.*?)</h3>\s*<p[^>]*>(.*?)</p>', text, re.S)]
        declared = [(q["name"], q["acceptedAnswer"]["text"]) for q in schema.get("mainEntity", [])]
        related = re.search(r'id="related-activities".*?</section>', text, re.S)
        related_ids = set(re.findall(r'href="/activities/(\d+)\.html"', related[0])) if related else set()
        if pages[path].h1_count != 1 or not re.search(r'id="participation"[^>]*data-nosnippet', text) or (
                not visible or visible != declared or not related_ids <= current_ids or
                not {"Article", "Offer", "FAQPage", "BreadcrumbList"} <= {node["@type"] for node in graph}):
            issues.append(path.name)
    check("详情摘要保护、FAQ 与结构化数据", issues)

    archive_links = [(path.relative_to(ROOT).as_posix(), rel) for path, page in pages.items()
                     for href, rel in page.links if urlsplit(href).path.lstrip("/") == ARCHIVE.lstrip("/")]
    check("归档仅有一个 nofollow 入口", [
        *([] if len(archive_links) == 1 and archive_links[0][0] == "activities/index.html"
          and "nofollow" in archive_links[0][1] else archive_links or ["缺少归档入口"]),
        *([ARCHIVE] if ARCHIVE in home or SITE + ARCHIVE in locations else []),
    ])

    check("关联站群外链", external_links((("calcwisehub.com", args.calcwisehub), ("fitcalcify.com", args.fitcalcify)))
          + root_site_links(args.root_site))

    cps_routes = json.loads((ROOT / "assets/cps-routes.json").read_text(encoding="utf-8")).get("routes", {})
    cps_issues = []
    for act_id in sorted(current_ids):
        act_path = activities / f"{act_id}.html"
        act_text = details.get(act_path, "")
        if not act_text or "noindex" in pages[act_path].robots:
            continue
        if 'class="ym-coupon-center-btn"' not in act_text or 'href="/coupons.html"' not in act_text:
            cps_issues.append(f"{act_path.name}: 缺少领券中心入口按钮")
            continue
        box_match = re.search(r'<aside class="jtk-partner-box"[^>]*data-nosnippet[^>]*>(.*?)</aside>', act_text, re.S)
        if not box_match:
            cps_issues.append(f"{act_path.name}: 缺少 data-nosnippet 叠加领券卡片")
            continue
        anchors = re.findall(r'<a\b[^>]*href="/go/([a-z0-9-]+)"[^>]*>', box_match[1])
        if not (4 <= len(anchors) <= 6):
            cps_issues.append(f"{act_path.name}: 返佣领券数量异常 ({len(anchors)})")
            continue
        bad_slugs = [slug for slug in anchors if slug not in cps_routes]
        if bad_slugs:
            cps_issues.append(f"{act_path.name}: 含无效返佣路由 {bad_slugs}")
        for raw_a in re.findall(r'<a\b[^>]*href="/go/[^"]+"[^>]*>', box_match[1]):
            if 'rel="sponsored nofollow noopener' not in raw_a:
                cps_issues.append(f"{act_path.name}: 返佣链接缺少 rel='sponsored nofollow noopener'")
                break
    check("全量有效活动100%自动挂载返佣领券", cps_issues)
    print(f"验收 {sum(checks)}/{len(checks)} 组通过")
    return all(checks)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all", action="store_true", required=True)
    parser.add_argument("--calcwisehub", type=Path, help="Complete exported HTML root of calcwisehub.com")
    parser.add_argument("--fitcalcify", type=Path, help="Complete exported HTML root of fitcalcify.com")
    parser.add_argument("--root-site", type=Path, help="Complete public HTML root of vooqqqm.com")
    raise SystemExit(0 if verify(parser.parse_args()) else 1)
