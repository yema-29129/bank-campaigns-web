#!/usr/bin/env python3
"""Build SEO + GEO (AI Search) optimized activity pages, bank/channel topic hubs,
directories, sitemap.xml, and LLM feeds from the public campaign API feed.

From the site checkout:
  curl -fsS 'https://mini.vooqqqm.com/api/campaigns.php?view=web-list' -o .tmp-sync/bank-web-list.json
  curl -fsS 'https://mini.vooqqqm.com/api/campaigns.php' -o .tmp-sync/bank-activity-rules.json
  python3 tools/generate-activity-pages.py .tmp-sync/bank-web-list.json --rules-feed .tmp-sync/bank-activity-rules.json --as-of YYYY-MM-DD
"""

import argparse
from datetime import date
from html import escape, unescape
from html.parser import HTMLParser
import ipaddress
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

from seo_geo import TITLES, llms_full, llms_index, prerender_home, revise_metadata, sitemap_xml, write_llms
from seo_guides import GUIDES, build_guides
from site_topic_menu import MENU_ASSETS, topic_menu

SITE = "https://bank.vooqqqm.com"
BRAND_MAIN = "羊毛助手·羊毛线报活动站"
SITE_NAME = "羊毛助手"
TITLE_SUFFIX = f"｜{SITE_NAME}"
SEO_REVISION_DATE = date(2026, 11, 22)
ENABLE_SUBSITE_ADSENSE = False
DIRECTORY = f"{SITE}/activities/"
TOPICS_URL = f"{SITE}/activities/topics/"
OUTPUT = Path(__file__).resolve().parents[1] / "activities"
TOPICS_OUTPUT = OUTPUT / "topics"

OVERSEAS_TOPIC = {
    "slug": "overseas-deals",
    "h1": "海外活动：香港、澳门、海淘与出境旅行",
    "desc": "全年查香港、澳门、海淘购物与出境旅行优惠，核对指定商户、卡种、参与条件和有效期。",
    "group": "card",
}

OVERSEAS_SUBCATEGORIES = {
    "hong-kong": (
        ("hk-food", "餐飲與茶飲"),
        ("hk-shopping", "超市與本地購物"),
        ("hk-transit-bills", "八達通、交通與繳費"),
        ("hk-payments", "港卡與電子錢包"),
    ),
    "macau": (
        ("mo-food-shopping", "餐飲與購物"),
        ("mo-stays-sights", "酒店與景點"),
        ("mo-payments-transit", "刷卡、支付與交通"),
    ),
    "shopping": (
        ("cross-border-stores", "跨境电商与平台优惠"),
        ("online-card-rewards", "外币网购回赠"),
        ("cross-border-delivery", "跨境配送与转运"),
    ),
    "travel": (
        ("flights", "机票与里程"),
        ("stays", "酒店与订房"),
        ("things-to-do", "景点与当地交通"),
        ("travel-data", "eSIM 与境外上网"),
        ("travel-payments", "境外刷卡、支付与取现"),
    ),
}

MANUAL_TOPICS = (
    {
        "slug": "dining-vouchers",
        "h1": "餐饮与到店消费券",
        "desc": "查餐饮消费券怎么领、到店满减怎么用。按地区查发券平台、参与门店、实付门槛、核销时间与退款规则，汇总全国及地方餐饮团购立减入口。",
        "lastmod": "2026-11-22",
        "group": "payment",
    },
    {
        "slug": "payment-limits",
        "h1": "银行卡支付限额与付款失败查询",
        "desc": "查农行、工行、邮储、中行、交行、招行在微信、支付宝、拼多多、抖音、京东与美团的支付限额及风控受限解除路径，核对借记卡与信用卡单笔单日额度。",
        "lastmod": "2026-12-15",
        "group": "payment",
    },
    {
        "slug": "travel-card-offers",
        "h1": "海外旅行、订房与信用卡优惠",
        "desc": "查 Agoda Mastercard 万事达 88 折、WeWa 86 折、香港汇丰 HSBC Trip.com 信用卡优惠码、AEON 信用卡积分兑换与 Apple Pay 绑卡回赠，核对发卡地与截止日期。",
        "lastmod": "2026-12-15",
        "group": "card",
    },
    {
        "slug": "hk-credit-card-rewards",
        "h1": "香港信用卡回贈與海外簽賬指南",
        "desc": "比較中銀 Chill Card、Go 卡、淘寶卡、雙幣卡及信銀國際 Motion 信用卡的 10% 回贈條件，查中銀狂賞飛登記、銀聯海外簽賬免手續費及 HSBC Red Apple Pay 回贈。",
        "lastmod": "2026-11-22",
        "group": "card",
    },
)

TEXT_FIELDS = (
    "title", "desc", "bankName", "awardDesc", "pathDesc",
    "region", "consumeChannel", "channel", "cardOrg", "recurringText",
    "minAmount", "discountAmount", "discountMin", "discountMax", "cashbackRate",
)
REQUIRED_FIELDS = ("title", "desc", "bankName")
EMBEDDED_URL = re.compile(r'https?://[^\s<>"\u3000-\u303f\uff00-\uffef]+', re.IGNORECASE)
RETIRED_VPN_OR_BF_RE = re.compile(r"黑[五伍]|黑色星期五|Black[\s-]*Friday|BlackFriday|Cyber[\s-]*Monday|网络星期一|\bVPN\b|Surfshark|NordVPN|CyberGhost|AdGuard|ExpressVPN|Proton\s*VPN|PureVPN", re.I)
INDEX_ROBOTS = "index,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1"
ARCHIVE_ROBOTS = "noindex,follow"
STATUS_MESSAGES = {
    "ended": "活动已结束。下方为历史归档资料，请查看当前有效活动目录或所属银行优惠专区了解最新活动。",
    "upcoming": "活动尚未正式开始，实际开放参与时间及名额请以官方规则为准。",
    "unavailable": "当前活动资料暂时无法核实。下方为此前发布的历史归档资料。",
}
STATUS_MARKER = "<!-- activity-status -->"

BANK_PROFILES = (
    (re.compile(r"农业银行|农行"), "农行", ("中国农业银行", "农业银行", "农行", "农行掌银"), "abc"),
    (re.compile(r"工商银行|工行"), "工行", ("中国工商银行", "工商银行", "工行", "工银e生活"), "icbc"),
    (re.compile(r"建设银行|建行"), "建行", ("中国建设银行", "建设银行", "建行", "建行生活"), "ccb"),
    (re.compile(r"邮政储蓄|邮储"), "邮储银行", ("中国邮政储蓄银行", "邮储银行", "邮储"), "psbc"),
    (re.compile(r"中银信用卡|中银香港|中国银行（香港）"), "中银香港", ("中银香港", "中银信用卡", "港卡优惠"), "hk-overseas"),
    (re.compile(r"^中国银行|中国银行|中行"), "中国银行", ("中国银行", "中行", "缤纷生活"), "boc"),
    (re.compile(r"交通银行|交行|交银"), "交通银行", ("交通银行", "交行", "买单吧"), "bocom"),
    (re.compile(r"招商银行|招行"), "招商银行", ("招商银行", "招行", "掌上生活"), "cmb"),
    (re.compile(r"中信"), "中信银行", ("中信银行", "中信信用卡", "动卡空间"), "citic"),
    (re.compile(r"兴业"), "兴业银行", ("兴业银行", "兴业信用卡", "兴业生活"), "cib"),
    (re.compile(r"浦发|浦东发展"), "浦发银行", ("浦发银行", "浦发信用卡", "浦大喜奔"), "spdb"),
    (re.compile(r"民生"), "民生银行", ("中国民生银行", "民生银行", "全民生活"), "cmbc"),
    (re.compile(r"光大"), "光大银行", ("中国光大银行", "光大银行", "阳光惠生活"), "joint-stock"),
    (re.compile(r"广发"), "广发银行", ("广发银行", "广发信用卡", "发现精彩"), "joint-stock"),
    (re.compile(r"平安银行|平安信用卡|^平安$"), "平安银行", ("平安银行", "平安口袋银行"), "joint-stock"),
    (re.compile(r"华夏"), "华夏银行", ("华夏银行", "华彩生活"), "joint-stock"),
    (re.compile(r"宁波银行|上海银行|北京银行|广州银行|江苏银行|杭州银行|南京银行"), "城商银行", ("宁波银行", "城商行优惠"), "nbcb"),
    (re.compile(r"汇丰|恒生|渣打|星展|众安|ZA\s*Bank|Mox|大新|东亚|花旗", re.I), "香港银行", ("港卡优惠", "香港信用卡", "境外返现"), "hk-overseas"),
    (re.compile(r"银联|云闪付"), "中国银联", ("中国银联", "云闪付", "银联优惠"), "unionpay"),
)

TOPIC_SPECS = (
    {
        "slug": "wechat-pay",
        "short": "微信立减金",
        "h1": "银行卡立减活动汇总：微信立减金领取与支付满减",
        "title": "银行卡立减活动汇总：微信立减金怎么领、哪些卡能用",
        "desc": "实时汇总全国各大银行微信立减金、微信支付首绑立减、小程序领券及消费满减活动，包含农行、工行、建行、中行、邮储、招行等领取入口、时间与参与步骤。",
        "keywords": "微信立减金,微信立减金怎么领,银行微信立减金汇总,微信支付满减,农行微信立减金,工行微信立减金,建行微信立减金,中行立减金,2026银行羊毛",
        "kind": "channel",
        "match": lambda e: bool(re.search(r"微信|立减金", f'{e["title"]} {e["channel"]} {e["consumeChannel"]} {e["desc"]}')),
    },
    {
        "slug": "unionpay",
        "short": "云闪付优惠",
        "h1": "2026云闪付银行卡满减、消费券与银联立减优惠汇总",
        "title": "2026云闪付优惠活动大全：银联卡满减、政府消费券与刷卡返现汇总",
        "desc": "整理中国银联及云闪付APP最新银行卡满减、政府消费券、二维码支付立减、无界卡权益及线上线下核销规则，支持按银行与有效期查阅。",
        "keywords": "云闪付优惠,云闪付满减活动,银联立减,政府消费券,云闪付红包,62银联卡优惠,2026云闪付羊毛",
        "kind": "channel",
        "match": lambda e: bool(re.search(r"云闪付|银联", f'{e["title"]} {e["channel"]} {e["consumeChannel"]} {e["bankName"]}')),
    },
    {
        "slug": "alipay",
        "short": "支付宝优惠",
        "h1": "2026支付宝银行卡满减红包、首绑立减与消费优惠汇总",
        "title": "2026支付宝银行卡优惠汇总：绑卡立减、消费红包与分期满减攻略",
        "desc": "收录各家银行借记卡与信用卡在支付宝渠道的绑卡立减、支付红包、生活缴费满减与周周刷活动，提供详细领取入口与使用门槛说明。",
        "keywords": "支付宝银行卡优惠,支付宝满减,支付宝红包怎么领,支付宝首绑立减,银行卡支付宝活动,2026支付宝羊毛",
        "kind": "channel",
        "match": lambda e: bool(re.search(r"支付宝", f'{e["title"]} {e["channel"]} {e["consumeChannel"]} {e["desc"]}')),
    },
    {
        "slug": "red-packet",
        "short": "红包与消费券",
        "h1": "2026银行现金红包、数币红包与政府消费券领取汇总",
        "title": "2026银行现金红包与数字人民币数币红包、消费券领取入口汇总",
        "desc": "精选各银行手机银行抽奖现金红包、数字人民币（数币）消费红包、立减券及各地政府消费补贴活动，详解实名条件、开放时段与领券路径。",
        "keywords": "现金红包,数字人民币红包,数币红包,政府消费券,银行抽奖红包,立减券领取,2026薅羊毛",
        "kind": "channel",
        "match": lambda e: bool(re.search(r"红包|消费券|数币|数字人民币|立减券", f'{e["title"]} {e["channel"]} {e["desc"]}')),
    },
    {
        "slug": "credit-card",
        "short": "信用卡返现",
        "h1": "2026信用卡返现、刷卡金与消费满减活动大全",
        "title": "2026信用卡优惠活动大全：刷卡金返现、笔笔返与首绑立减实时汇总",
        "desc": "全网银行信用卡返现、刷卡金、账单立减、积分兑换及新绑卡福利一站式查询，覆盖国有六大行、全国股份制银行及港澳外资信用卡。",
        "keywords": "信用卡返现,信用卡活动,刷卡金,信用卡满减,信用卡羊毛,Visa返现,万事达返现,银联信用卡优惠",
        "kind": "channel",
        "match": lambda e: bool(e["isCredit"] or re.search(r"信用卡|刷卡金|返现", f'{e["title"]} {e["desc"]}')),
    },
    {
        "slug": "hk-overseas",
        "short": "港卡与境外返现",
        "h1": "2026港卡及境外消费返现优惠汇总（香港汇丰/中银香港/银联/Visa/万事达）",
        "title": "2026港卡优惠与出境游境外消费返现汇总：香港银行卡及国际卡组织攻略",
        "desc": "汇总香港汇丰、中银香港、渣打、恒生、众安等港卡优惠，以及内地信用卡赴港澳、日本、东南亚、欧美境外线下刷卡与Apple Pay高额返现活动。",
        "keywords": "港卡优惠,香港信用卡返现,境外消费返现,中银香港优惠,香港汇丰信用卡,出境游刷卡返现,Visa境外返现,万事达返现",
        "kind": "channel",
        "match": lambda e: bool(re.search(r"香港|澳门|境外|海外|汇丰|渣打|恒生|中银信用卡|星展|众安|Visa|万事达|Mastercard|JCB", f'{e["title"]} {e["bankName"]} {e["region"]}', re.I)),
    },
    {
        "slug": "jd-douyin-meituan",
        "short": "京东/抖音/美团",
        "h1": "2026京东支付、抖音支付与美团银行卡满减优惠汇总",
        "title": "2026京东支付/抖音支付/美团/拼多多银行卡立减与满减活动大全",
        "desc": "整理网购与外卖高频平台（京东支付、抖音支付、美团支付、拼多多、淘宝）绑卡立减、随机减及大促满减银行优惠，买前先查省钱攻略。",
        "keywords": "京东支付优惠,抖音支付满减,美团银行卡立减,网购银行卡满减,抖音首绑立减,京东立减券",
        "kind": "channel",
        "match": lambda e: bool(re.search(r"京东|抖音|美团|拼多多|多多支付|淘宝|唯品会", f'{e["title"]} {e["channel"]} {e["consumeChannel"]} {e["desc"]}')),
    },
    {
        "slug": "travel-fuel",
        "short": "加油充电与出行",
        "h1": "2026加油充电、地铁公交打车与12306高铁机票银行优惠汇总",
        "title": "2026车主加油充电满减与12306高铁、地铁公交打车银行卡优惠攻略",
        "desc": "收录中石化/中石油加油满减、新能源充电立减、12306买火车票优惠、滴滴打车、一分钱乘地铁公交及携程机票酒店立减活动。",
        "keywords": "加油优惠,加油满200减20,12306购票优惠,地铁一分钱乘车,打车银行卡满减,中石化云闪付优惠,车主信用卡优惠",
        "kind": "channel",
        "match": lambda e: bool(re.search(r"加油|石化|石油|充电|地铁|公交|打车|滴滴|12306|铁路|高铁|机票|出行|停车|ETC|高速", f'{e["title"]} {e["desc"]}')),
    },
    {
        "slug": "abc",
        "short": "农业银行",
        "h1": "2026中国农业银行（农行）最新优惠活动汇总",
        "title": "2026农业银行优惠活动汇总：农行微信立减金、掌银数币红包与信用卡返现",
        "desc": "每日更新中国农业银行（农行掌银）最新微信立减金、数币红包、省市分行掌银抽奖、信用卡天天返现及消费满减活动，附详细领取路径。",
        "keywords": "农业银行优惠活动,农行微信立减金,农行掌银羊毛,农行信用卡返现,农行数币红包,中国农业银行满减,2026农行羊毛",
        "kind": "bank",
        "match": lambda e: bool(re.search(r"农业银行|农行", e["bankName"])),
    },
    {
        "slug": "icbc",
        "short": "工商银行",
        "h1": "2026中国工商银行（工行）最新优惠活动汇总",
        "title": "2026工商银行优惠活动汇总：工行微信立减金、工银e生活与爱购满减攻略",
        "desc": "实时整理中国工商银行（工行手机银行、工银e生活）微信立减金、支付宝满减、任务中心抽奖、爱购消费券及信用卡境外返现活动。",
        "keywords": "工商银行优惠活动,工行微信立减金,工银e生活优惠,工行爱购,工行信用卡返现,工行任务中心抽奖,2026工行羊毛",
        "kind": "bank",
        "match": lambda e: bool(re.search(r"工商银行|工行", e["bankName"])),
    },
    {
        "slug": "ccb",
        "short": "建设银行",
        "h1": "2026中国建设银行（建行）最新优惠活动汇总",
        "title": "2026建设银行优惠活动汇总：建行生活消费券、微信立减金与惠省钱攻略",
        "desc": "汇总中国建设银行（建行手机银行、建行生活APP）最新惠省钱微信立减金、会员等级权益、外卖餐饮满减券及龙卡信用卡境外返现规则。",
        "keywords": "建设银行优惠活动,建行微信立减金,建行生活优惠券,建行惠省钱,龙卡信用卡返现,建行羊毛汇总",
        "kind": "bank",
        "match": lambda e: bool(re.search(r"建设银行|建行", e["bankName"])),
    },
    {
        "slug": "boc",
        "short": "中国银行",
        "h1": "2026中国银行（中行）最新优惠活动汇总",
        "title": "2026中国银行优惠活动汇总：中行微信立减金、福仔云游记与信用卡返现",
        "desc": "整理中国银行手机银行、缤纷生活APP最新微信立减金、首绑立减、云闪付云网立减券、跨境消费返现及月月领权益参与指南。",
        "keywords": "中国银行优惠活动,中行微信立减金,中行手机银行羊毛,缤纷生活优惠,中行信用卡返现,中行立减金怎么领",
        "kind": "bank",
        "match": lambda e: bool(re.search(r"^中国银行|中国银行（(?!香港)|^中行", e["bankName"])) and "香港" not in e["bankName"],
    },
    {
        "slug": "psbc",
        "short": "邮储银行",
        "h1": "2026中国邮政储蓄银行（邮储）最新优惠活动汇总",
        "title": "2026邮储银行优惠活动汇总：邮储微信立减金、闪光卡与周末满减攻略",
        "desc": "收录中国邮政储蓄银行借记卡与信用卡最新微信立减金、支付宝满减、邮储生活权益、各地分行专属立减及消费达标领券活动。",
        "keywords": "邮储银行优惠活动,邮政银行微信立减金,邮储信用卡满减,邮储闪光卡权益,中国邮政储蓄银行羊毛",
        "kind": "bank",
        "match": lambda e: bool(re.search(r"邮政储蓄|邮储", e["bankName"])),
    },
    {
        "slug": "bocom",
        "short": "交通银行",
        "h1": "2026交通银行（交行）最新优惠活动汇总",
        "title": "2026交通银行优惠活动汇总：买单吧最红星期五、刷卡金与首绑立减攻略",
        "desc": "汇总交通银行信用卡及借记卡最新买单吧活动、最红星期五加油超市立减、抖音微信支付宝立减及出境游刷卡金返现规则。",
        "keywords": "交通银行优惠活动,交行信用卡刷卡金,买单吧优惠,最红星期五,交行微信立减金,交通银行羊毛",
        "kind": "bank",
        "match": lambda e: bool(re.search(r"交通银行|交行|交银", e["bankName"])),
    },
    {
        "slug": "cmb",
        "short": "招商银行",
        "h1": "2026招商银行（招行）最新优惠活动汇总",
        "title": "2026招商银行优惠活动汇总：掌上生活饭票影票、一网通立减与消费返现",
        "desc": "整理招商银行APP及掌上生活最新现金红包、微信支付宝满减、黄金红包抽奖及信用卡境外消费返现活动，附直达参与口令或路径。",
        "keywords": "招商银行优惠活动,招行掌上生活优惠,招行红包口令,招行信用卡返现,招商银行一网通满减,招行羊毛",
        "kind": "bank",
        "match": lambda e: bool(re.search(r"招商银行|招行", e["bankName"])),
    },
    {
        "slug": "citic",
        "short": "中信银行",
        "h1": "2026中信银行最新优惠活动汇总",
        "title": "2026中信银行优惠活动汇总：动卡空间9分享兑、联名卡满减与刷卡返现",
        "desc": "汇总中信银行信用卡与储蓄卡最新动卡空间福利、抖音京东美团联名卡笔笔立减、9分享兑及境外消费返现活动规则。",
        "keywords": "中信银行优惠活动,中信信用卡满减,动卡空间9分享兑,中信联名卡优惠,中信银行微信立减金",
        "kind": "bank",
        "match": lambda e: bool(re.search(r"中信", e["bankName"])),
    },
    {
        "slug": "cib",
        "short": "兴业银行",
        "h1": "2026兴业银行最新优惠活动汇总",
        "title": "2026兴业银行优惠活动汇总：兴业生活立减金、微信支付宝满减与返现",
        "desc": "收录兴业银行信用卡与借记卡在微信、支付宝、云闪付、京东、美团等渠道的最新首绑立减、随机立减及消费达标返现活动。",
        "keywords": "兴业银行优惠活动,兴业信用卡满减,兴业生活优惠券,兴业微信立减金,兴业银行羊毛",
        "kind": "bank",
        "match": lambda e: bool(re.search(r"兴业", e["bankName"])),
    },
    {
        "slug": "spdb",
        "short": "浦发银行",
        "h1": "2026浦发银行最新优惠活动汇总",
        "title": "2026浦发银行优惠活动汇总：浦大喜奔超6红包、微信立减金与境外返现",
        "desc": "汇总浦发银行信用卡及借记卡最新消费抽刷卡金、微信支付宝立减、Visa/万事达境外1%笔笔返现及商户满减活动。",
        "keywords": "浦发银行优惠活动,浦发信用卡刷卡金,浦大喜奔红包,浦发境外返现,浦发微信立减金",
        "kind": "bank",
        "match": lambda e: bool(re.search(r"浦发|浦东发展", e["bankName"])),
    },
    {
        "slug": "cmbc",
        "short": "民生银行",
        "h1": "2026中国民生银行最新优惠活动汇总",
        "title": "2026民生银行优惠活动汇总：全民生活福利、信用卡满减与支付立减",
        "desc": "整理中国民生银行信用卡与储蓄卡最新微信、支付宝、抖音、京东立减优惠及全民生活APP专属消费券领取方式。",
        "keywords": "民生银行优惠活动,民生信用卡满减,全民生活优惠,民生银行立减金,民生羊毛",
        "kind": "bank",
        "match": lambda e: bool(re.search(r"民生", e["bankName"])),
    },
    {
        "slug": "nbcb",
        "short": "宁波及城商行",
        "h1": "2026宁波银行及热门城商行最新优惠活动汇总",
        "title": "2026宁波银行/上海银行/北京银行/广州银行微信立减金与消费满减汇总",
        "desc": "精选宁波银行、上海银行、北京银行、广州银行、江苏银行等优质地方城商行高额微信立减金、绑卡红包与本地商超加油满减活动。",
        "keywords": "宁波银行优惠活动,宁波银行微信立减金,上海银行优惠,北京银行满减,广州银行信用卡优惠,城商行羊毛",
        "kind": "bank",
        "match": lambda e: bool(re.search(r"宁波银行|上海银行|北京银行|广州银行|江苏银行|杭州银行|南京银行", e["bankName"])),
    },
    {
        "slug": "joint-stock",
        "short": "平安/广发/光大/华夏",
        "h1": "2026平安银行、广发银行、光大银行与华夏银行优惠活动汇总",
        "title": "2026平安银行/广发信用卡/光大阳光惠生活/华夏银行立减金与返现汇总",
        "desc": "实时汇总平安银行口袋银行、广发银行发现精彩、光大银行阳光惠生活及华夏银行华彩生活最新首绑立减、微信支付宝满减、信用卡返现与商超餐饮优惠规则。",
        "keywords": "平安银行优惠活动,广发信用卡满减,光大银行优惠,华夏银行信用卡优惠,平安口袋银行立减金,广发发现精彩返现",
        "kind": "bank",
        "match": lambda e: bool(re.search(r"平安银行|平安信用卡|^平安$|广发|光大|华夏", e["bankName"])),
    },
)


def normalize_brand(value):
    text = (
        value.replace("好羊毛银行活动站", BRAND_MAIN)
        .replace("好羊毛助手Pro", BRAND_MAIN)
        .replace("羊毛助手Pro", BRAND_MAIN)
        .replace("境外（含黑五海淘线上及线下）", "境外（含海淘线上及线下）")
        .replace("黑五网一海淘大促周期", "跨境海淘大促周期")
        .replace("黑五网一海淘季", "跨境海淘季")
        .replace("黑五及年末出境购物季", "年末出境购物季")
        .replace("黑五海淘商户礼遇", "跨境海淘商户礼遇")
        .replace("海外黑五海淘网站", "海外海淘网站")
        .replace("海外黑五线上电商网站", "海外线上电商网站")
        .replace("海外黑五线上电商平台", "海外线上电商平台")
        .replace("海外黑五网站", "海外电商网站")
        .replace("若黑五海淘", "若跨境海淘")
        .replace("11月27日黑五", "指定推广日")
        .replace("“黑五海淘季”或", "")
        .replace("；该活动不是黑五专属活动", "")
    )
    return re.sub(r"黑五(?:网一)?", "跨境", text)


def clean_line(value):
    return " ".join((value or "").split())


def truncate_clean(text, max_len):
    text = clean_line(text)
    if len(text) <= max_len:
        return text
    cut = text[: max_len - 1]
    for sep in ("。", "；", "，", "、", " "):
        idx = cut.rfind(sep)
        if idx >= int(max_len * 0.65):
            return cut[:idx] + "…"
    return cut + "…"


def safe_source(url):
    try:
        parsed = urlsplit(url)
    except ValueError:
        return False
    host = parsed.hostname
    if (
        parsed.scheme != "https" or not host or parsed.username or parsed.password
        or "\\" in url or any(char.isspace() or ord(char) < 32 for char in url)
        or host == "localhost" or host.endswith(".local")
    ):
        return False
    try:
        if not ipaddress.ip_address(host).is_global:
            return False
    except ValueError:
        pass
    return True


def resolve_bank_profile(bank_name):
    for pattern, short, aliases, topic_slug in BANK_PROFILES:
        if pattern.search(bank_name):
            return short, aliases, topic_slug
    short = re.sub(r"^中国", "", bank_name).strip() or bank_name
    return short, (bank_name, short), None


SEARCH_NAME_RULES = (
    (re.compile(r"中国农业银行|^农业银行$"), "农业银行"),
    (re.compile(r"中国工商银行"), "工商银行"),
    (re.compile(r"中国建设银行"), "建设银行"),
    (re.compile(r"中国邮政储蓄银行"), "邮储银行"),
    (re.compile(r"中国民生银行"), "民生银行"),
    (re.compile(r"中国光大银行"), "光大银行"),
    (re.compile(r"中国银行（香港）|中银信用卡（中国香港）"), "中银香港"),
    (re.compile(r"建设银行（亚洲）"), "香港建行亚洲"),
    (re.compile(r"信银国际（香港）"), "香港信银国际"),
    (re.compile(r"上海商业银行（香港）"), "香港上海商业银行"),
)

TITLE_PREFIX_EXPANSIONS = (
    (re.compile(r"^农行"), "农业银行"),
    (re.compile(r"^工行|^工银"), "工商银行"),
    (re.compile(r"^建行"), "建设银行"),
    (re.compile(r"^中行"), "中国银行"),
    (re.compile(r"^邮储(?!银行)"), "邮储银行"),
    (re.compile(r"^交行"), "交通银行"),
    (re.compile(r"^招行"), "招商银行"),
    (re.compile(r"^兴业(?!银行)"), "兴业银行"),
    (re.compile(r"^浦发(?!银行)"), "浦发银行"),
    (re.compile(r"^民生(?!银行)"), "民生银行"),
    (re.compile(r"^光大(?!银行)"), "光大银行"),
)


def preferred_search_name(bank_name):
    for pattern, name in SEARCH_NAME_RULES:
        if pattern.search(bank_name):
            return name
    if match := re.fullmatch(r"(.+?)（(?:中国)?香港）", bank_name):
        name = match.group(1)
        return name if name.startswith("香港") else f"香港{name}"
    return bank_name


def build_search_title(entry, bank_short, bank_aliases, primary_benefit):
    """Create a natural query-shaped title without keyword-stuffed boilerplate."""
    raw_title = clean_line(entry["title"])
    is_current_seo_batch = True
    separator = "："
    title = re.sub(r"\s*[·•・]\s*", separator, raw_title, count=1)
    title = re.sub(r"\s*[·•・]\s*", "", title)
    for pattern, replacement in TITLE_PREFIX_EXPANSIONS:
        if pattern.search(title):
            title = pattern.sub(replacement, title, count=1)
            break

    preferred_name = preferred_search_name(entry["bankName"])
    institution_core = re.sub(r"(?:银行|信用卡|银行卡|卡组织|卡)$", "", preferred_name)
    institution_parts = [
        part for part in re.split(r"[/／×&与·•・\s]+", preferred_name)
        if len(part) >= 2
    ]
    latin_tokens = re.findall(r"[A-Za-z][A-Za-z0-9]{1,}", preferred_name)
    title_institution_tokens = re.findall(r"[\u4e00-\u9fffA-Za-z]{2,10}银行", raw_title)
    mentions_institution = (
        entry["bankName"] in raw_title
        or preferred_name in title
        or (len(preferred_name.replace("银行", "")) >= 2 and preferred_name.replace("银行", "") in raw_title)
        or (len(institution_core) >= 2 and institution_core in raw_title)
        or any(part in raw_title for part in institution_parts)
        or any(token.lower() in raw_title.lower() for token in latin_tokens)
        or any(entry["bankName"].endswith(token) for token in title_institution_tokens)
        or bank_short in raw_title
        or any(alias in raw_title for alias in bank_aliases)
    )
    generic_institution = is_current_seo_batch and bank_name_is_generic(entry["bankName"])
    if not mentions_institution and not generic_institution and preferred_name and len(preferred_name) <= 14:
        title = f"{preferred_name}：{title}"

    if "卡组织返现" in title:
        card_org = clean_line(entry.get("cardOrg", "")).replace(",", "/").replace("，", "/")
        card_org = card_org or "Visa/万事达"
        scope = f'{entry["region"]} {entry["desc"]}'
        spend_scope = "境外消费" if re.search(r"境外|海外|香港|澳门|台湾", scope) else "消费"
        title = title.replace("卡组织返现", f"{card_org}{spend_scope}返现")

    title = re.sub(
        r"满(\d+(?:\.\d+)?)元?减(\d+(?:\.\d+)?)(?!(?:[\d%元]|美元|港币|澳门元|日元|英镑|欧元))",
        r"满\1减\2元",
        title,
    )
    title = re.sub(r"银行银行", "银行", title)
    title = re.sub(r"信用卡信用卡", "信用卡", title)
    title = clean_line(title).strip("：:|- ")

    full_body = f'{entry.get("desc", "")} {entry.get("awardDesc", "")} {entry.get("pathDesc", "")}'
    if "易思汇" in full_body and "易思汇" not in title and re.search(r"留学|学费", title):
        for source, replacement in (
            ("境外线上交学费", "易思汇留学交学费"),
            ("境外留学", "易思汇留学"),
            ("留学", "易思汇留学"),
        ):
            if source in title:
                title = title.replace(source, replacement, 1)
                break

    has_offer_language = bool(re.search(
        r"活动|优惠|優惠|立减|满减|减|減|返现|返現|返|回赠|回贈|红包|消费券|刷卡金|积分|抽|赢|折扣|低至|折|半价|特卖|特价|免费|免|送|領|领|赠|贈|券|礼|禮",
        title,
    ))
    if not has_offer_language:
        generic_card_benefit = primary_benefit in ("信用卡优惠", "储蓄卡优惠", "银行卡优惠")
        if title.endswith(("信用卡", "储蓄卡", "银行卡")) or generic_card_benefit:
            title = f"{title}优惠活动"
        else:
            title = f"{title}{primary_benefit}活动"
    elif len(title) < 14 and not title.endswith("活动"):
        title = f"{title}活动"
    return title


def bank_name_is_generic(bank_name):
    """Categories such as government coupons must not be prepended as an issuer."""
    return bool(re.fullmatch(
        r"政府消费券|消费券|优惠活动|有奖发票|惠民活动|境外优惠|其他",
        clean_line(bank_name),
    ))


ENABLE_ACTION_NOSNIPPET = True


def short_title(title):
    title = re.sub(r"[:：]+", "：", clean_line(title)).strip("：，、 ·|-_")
    if len(title) > 29:
        original = title
        title = title[:29]
        # Prefer dropping the incomplete trailing number to publishing a cut value.
        if title[-1:].isdigit() and original[29:30] and re.match(r"[\d.%折元万亿]", original[29]):
            title = re.sub(r"\d+(?:\.\d*)?$", "", title)
        title = title.rstrip("：，、 ·|-_")
    return f"{title}｜羊毛助手"


def build_seo_title(entry, search_title, bank_short=None):
    if entry["id"] == "759":
        return "悠游吉林冰雪旅游消费券：云闪付微信85折领取｜羊毛助手"
    candidate = clean_line(search_title)
    candidate = re.sub(r"^吉林省文化和旅游厅：吉林省文旅厅：", "吉林省文旅厅：", candidate)
    candidate = re.sub(r"^([^：]{2,16})：\1：", r"\1：", candidate)
    if len(candidate) > 29:
        bank_short = bank_short or entry.get("seo", {}).get("bank_short") or resolve_bank_profile(entry["bankName"])[0]
        if bank_short and bank_short not in entry["title"] and not bank_name_is_generic(entry["bankName"]):
            candidate = f"{bank_short}：{entry['title']}"
        else:
            candidate = entry["title"]
    return short_title(candidate)


def build_seo_description(entry, search_title, card_label=None):
    desc = clean_line(entry["desc"]).lstrip("：: ")
    bank_name = clean_line(entry["bankName"])
    card_label = card_label or entry["seo"]["card_label"]
    if desc.startswith(bank_name):
        prefix = ""
        card_part = f"；适用卡种：{card_label}"
    else:
        prefix = f"{bank_name}（{card_label}）："
        card_part = ""
    channel = truncate_clean(entry["channel"] or entry["consumeChannel"], 36)
    channel_part = f"；渠道：{channel}" if channel else ""
    region = truncate_clean(entry["region"] or "全国/以官方规则为准", 48)
    status_part = "；已结束，仅供查阅历史规则" if entry["status"] == "ended" else ""
    suffix = (
        f"{card_part}{channel_part}；地区：{region}；"
        f"截止 {entry['validTo']}{status_part}。查看领取入口、达标门槛与名额限制。"
    )
    desc_limit = max(1, 150 - len(prefix) - len(suffix))
    return f"{prefix}{truncate_clean(desc, desc_limit)}{suffix}"


def build_discount_phrase(entry):
    title = clean_line(entry["title"])
    title_patterns = (
        r"满\d+(?:\.\d+)?(?:元|美元|港币|澳门元|日元|英镑|欧元)?减\d+(?:\.\d+)?(?:元|美元|港币|澳门元|日元|英镑|欧元)",
        r"(?:随机|最高|笔笔)?返\d+(?:\.\d+)?%",
        r"(?:最高)?减\d+(?:\.\d+)?%",
        r"低至\d+(?:\.\d+)?折",
        r"最高\d+(?:\.\d+)?折",
        r"住\S{0,3}免\S{0,3}",
        r"满\d+(?:\.\d+)?(?:元)?抽\d+(?:\.\d+)?元(?:京东E卡|礼品卡|红包|立减金)",
        r"抽\d+(?:\.\d+)?元(?:京东E卡|礼品卡|红包|立减金)",
        r"\d+(?:\.\d+)?元(?:微信|支付宝)?立减金",
    )
    for pattern in title_patterns:
        if match := re.search(pattern, title):
            return match.group(0)

    rate = entry.get("cashbackRate") or ""
    d_amt = entry.get("discountAmount") or ""
    d_max = entry.get("discountMax") or ""
    d_min = entry.get("discountMin") or ""
    m_amt = entry.get("minAmount") or ""
    if d_amt and m_amt and m_amt not in ("0", "0.00", "0.01"):
        return f"满{m_amt}减{d_amt}元"
    if d_amt:
        return f"立减{d_amt}元"
    if d_min and d_max and d_min != d_max:
        return f"随机减{d_min}~{d_max}元"
    if d_max:
        return f"最高立减{d_max}元"
    if rate:
        return f"返现{rate}" if "%" in rate else f"返现{rate}%"
    m = re.search(r"(满\d+(?:\.\d+)?减\d+(?:\.\d+)?元?|立减\d+(?:\.\d+)?元|最高\d+元|返现\d+%?|\d+元(?:微信)?立减金)", title)
    return m.group(1) if m else "专属优惠权益"


def build_search_intent_keywords(entry, combined, bank_short, card_label, benefit_tags, discount_phrase):
    """Return natural long-tail phrases people may actually search for."""
    phrases = []

    def add(value):
        value = clean_line(value).strip("，,、/：:|- ")
        if value and value not in phrases:
            phrases.append(value)

    full_text = f'{combined} {entry.get("awardDesc", "")} {entry.get("pathDesc", "")}'
    for pattern, values in (
        (r"易思汇", ("易思汇留学缴费优惠规则", "易思汇优惠次数限制", "易思汇报名方式")),
        (r"飞汇|Flywire", ("飞汇Flywire留学缴费优惠", "Flywire学费支付优惠", "飞汇报名方式")),
        (r"mc1percentrebate", ("mc1percentrebate", "Mastercard 1%海外回贈")),
        (r"海淘", ("海淘优惠", "信用卡海淘返现")),
        (r"境外|海外|出境", ("境外消费返现", "出境游信用卡优惠")),
        (r"Apple\s*Pay", ("Apple Pay优惠", "Apple Pay返现")),
        (r"酒店|住宿|房型|客房", ("酒店优惠", "酒店预订优惠")),
        (r"充电|新能源", ("新能源充电优惠", "信用卡充电满减")),
        (r"有奖发票", ("有奖发票活动", "发票抽奖红包")),
        (r"消费券", ("政府消费券", "消费券领取")),
        (r"Visa", ("Visa信用卡优惠", "Visa境外返现")),
        (r"万事达|Mastercard", ("万事达信用卡优惠", "万事达境外返现")),
        (r"运通|American\s*Express", ("美国运通信用卡优惠", "运通卡返现")),
        (r"租车", ("境外租车优惠", "租车优惠券")),
        (r"交通|机票|高铁|火车|地铁|公交", ("出行优惠", "交通优惠")),
        (r"PlayStation|PS\s*Plus|PSN", ("PlayStation优惠", "PS Plus会员优惠")),
        (r"(?<!手机)电脑|平板|数码|iPhone|iPad|MacBook|AirPods|华为手机|小米手机|三星手机|购机|买手机", ("数码产品优惠", "手机电脑优惠")),
        (r"外卖|美团|饿了么", ("外卖满减", "银行卡外卖优惠")),
        (r"\bChill\b", ("中銀 Chill Card", "Chill Card 10%回贈", "中銀信用卡Chill Card")),
        (r"Motion|信银|信銀", ("信銀國際 Motion 信用卡", "inMotion 信用卡回贈", "Motion信用卡優惠")),
        (r"Agoda", ("Agoda Mastercard 88折", "Agoda 信用卡優惠", "Agoda訂房折扣")),
        (r"Trip\.com|携程", ("Trip.com 信用卡優惠 2026", "HSBC Trip.com 優惠", "携程信用卡满减")),
        (r"AEON", ("AEON 信用卡積分", "香港 AEON 信用卡優惠")),
        (r"汇丰|匯豐|HSBC", ("HSBC 信用卡優惠", "HSBC Red 信用卡 Apple Pay", "香港匯豐信用卡回贈")),
        (r"WeWa|安信", ("WeWa 信用卡優惠", "Agoda WeWa 折扣")),
        (r"Go\s*卡|SOGO|崇光|狂赏|狂賞|淘寶|双币|雙幣|扣账|扣賬", ("中銀 Go 卡回贈", "中銀狂賞飛", "中銀信用卡海外簽賬")),
        (r"恒生.*12306|12306.*恒生", ("恒生 12306", "香港恒生卡12306回贈")),
        (r"12306", ("12306购票优惠", "银行卡买火车票立减")),
        (r"富邦", ("富邦信用卡迎新", "香港富邦信用卡優惠")),
        (r"新加坡", ("中国工商银行新加坡分行", "新加坡刷卡返现优惠")),
        (r"华夏银行|华夏信用卡|华夏优享", ("华夏银行信用卡优惠", "办理华夏银行信用卡福利")),
        (r"广州银行", ("广州银行信用卡", "广银信用卡优惠")),
    ):
        if re.search(pattern, full_text, re.I):
            for value in values:
                add(value)

    if discount_phrase != "专属优惠权益":
        add(f"{bank_short}{discount_phrase}")
    if benefit_tags:
        add(f"{bank_short}{benefit_tags[0]}")
    add(f"{bank_short}优惠活动" if card_label == "不限卡种" else f"{bank_short}{card_label}优惠")

    region_tokens = [
        token for token in re.split(r"[-,，、/（）()\s]+", entry["region"] or "")
        if 2 <= len(token) <= 8 and token not in {"全国", "境外", "线上", "线下"}
    ]
    if region_tokens and benefit_tags:
        add(f"{region_tokens[-1]}{benefit_tags[0]}")
    return phrases


def extract_seo_meta(entry):
    bank_name = entry["bankName"]
    bank_short, bank_aliases, bank_topic = resolve_bank_profile(bank_name)
    title = entry["title"]
    combined = f'{title} {entry["desc"]} {entry["channel"]} {entry["consumeChannel"]} {entry["cardOrg"]}'
    year = entry["validTo"][:4] if entry.get("validTo") else "2026"

    is_credit = bool(entry.get("isCredit") or "信用卡" in combined)
    is_financial_offer = bool(re.search(
        r"银行|信用卡|储蓄卡|借记卡|银行卡|银联|Visa|万事达|Mastercard|运通|JCB",
        f'{bank_name} {entry["cardOrg"]} {combined}',
        re.I,
    ))
    card_label = "信用卡" if is_credit else (
        "储蓄卡" if re.search(r"储蓄卡|借记卡", combined)
        else "银行卡" if is_financial_offer else "不限卡种"
    )

    is_current_seo_batch = True
    base_benefit_specs = (
        (r"微信立减金|微信.*立减", "微信立减金"),
        (r"数币|数字人民币", "数币红包"),
        (r"云闪付", "云闪付满减"),
        (r"支付宝", "支付宝立减"),
        (r"刷卡金", "刷卡金"),
        (r"返现", "消费返现"),
        (r"红包", "现金红包"),
        (r"消费券", "消费券"),
        (r"京东", "京东支付立减"),
        (r"抖音", "抖音支付立减"),
        (r"美团", "美团支付立减"),
    )
    current_batch_benefit_specs = (
        (r"海淘", "海淘返现"),
        (r"境外|海外|出境", "境外消费优惠"),
        (r"酒店|住宿|房型|客房", "酒店优惠"),
        (r"充电|新能源", "充电优惠"),
        (r"有奖发票", "有奖发票"),
        (r"Apple\s*Pay", "Apple Pay优惠"),
        (r"租车", "租车优惠"),
        (r"交通|机票|高铁|火车|地铁|公交", "出行优惠"),
        (r"PlayStation|PS\s*Plus|PSN", "PlayStation优惠"),
    )
    benefit_tags = []
    benefit_specs = base_benefit_specs + (current_batch_benefit_specs if is_current_seo_batch else ())
    for pat, label in benefit_specs:
        if (
            is_current_seo_batch and label == "京东支付立减"
            and "京东E卡" in combined and "京东支付" not in combined
        ):
            continue
        if re.search(pat, combined):
            benefit_tags.append(label)
    primary_benefit = benefit_tags[0] if benefit_tags else (
        "专属优惠" if card_label == "不限卡种" else f"{card_label}优惠"
    )

    search_title = build_search_title(entry, bank_short, bank_aliases, primary_benefit)
    seo_title = build_seo_title(entry, search_title, bank_short)
    seo_desc = build_seo_description(entry, search_title, card_label)
    discount_phrase = build_discount_phrase(entry)
    intent_keywords = build_search_intent_keywords(
        entry, combined, bank_short, card_label, benefit_tags, discount_phrase,
    ) if is_current_seo_batch else []

    # Build deduplicated per-page <meta name="keywords">
    card_keyword = f"{bank_short}优惠活动" if card_label == "不限卡种" else f"{bank_short}{card_label}优惠"
    kw_pool = [
        search_title,
        title,
        bank_name,
        *intent_keywords,
        *bank_aliases,
        f"{bank_short}优惠活动",
        card_keyword,
        primary_benefit,
        *benefit_tags[:3],
    ]
    for ch in re.split(r"[,，、/\s]+", f'{entry["channel"]},{entry["consumeChannel"]},{entry["cardOrg"]}'):
        ch = ch.strip()
        if 2 <= len(ch) <= 10:
            kw_pool.append(ch)
    if entry["region"] and len(entry["region"]) <= 12:
        kw_pool.append(entry["region"])
    kw_pool.extend([f"{year}{bank_short}优惠活动", f"{year}银行优惠"])
    keywords = []
    seen_kw = set()
    for kw in kw_pool:
        kw = kw.strip()
        if kw and kw not in seen_kw:
            seen_kw.add(kw)
            keywords.append(kw)
        if len(keywords) >= (14 if is_current_seo_batch else 10):
            break

    return {
        "bank_short": bank_short,
        "bank_topic": bank_topic,
        "card_label": card_label,
        "primary_benefit": primary_benefit,
        "discount_phrase": discount_phrase,
        "search_title": search_title,
        "seo_title": seo_title,
        "seo_desc": seo_desc,
        "keywords": ",".join(keywords),
    }


def _safe_auto_id(raw_id):
    text = str(raw_id or "")
    return int(text) if text.isdigit() and len(text) <= 10 else 0


def _normalized_created_ts(entry):
    text = str(entry.get("createdAtRaw") or entry.get("datePublished") or "").strip().replace("/", "-").replace("T", " ")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return text + " 00:00:00"
    return text[:19] if re.match(r"^\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}", text) else text


def mark_exact_duplicates(entries):
    """Consolidate equivalent campaign records into one canonical page."""
    fields = (
        "title", "bankName", "validFrom", "validTo", "desc", "awardDesc",
        "pathDesc", "region", "channel", "consumeChannel", "cardOrg",
    )
    groups = {}
    for entry in entries:
        key = tuple(entry.get(field, "") for field in fields)
        groups.setdefault(key, []).append(entry)
    for group in groups.values():
        if len(group) < 2:
            continue
        primary = max(group, key=lambda item: (item["lastmod"], _normalized_created_ts(item), _safe_auto_id(item["id"]), str(item["id"])))
        for entry in group:
            if entry is not primary:
                entry["duplicate_of"] = primary["id"]


def disambiguate_search_titles(entries):
    """Keep every indexable page title unique using meaningful page data."""
    groups = {}
    for entry in entries:
        if entry.get("duplicate_of"):
            continue
        groups.setdefault(entry["seo"]["search_title"], []).append(entry)
    for base_title, group in groups.items():
        if len(group) < 2:
            continue
        regions = [re.sub(r"[（）()]", "", clean_line(entry["region"] or "全国")) for entry in group]
        end_dates = [entry["validTo"] for entry in group]
        for entry, region in zip(group, regions):
            if len(set(regions)) == len(regions):
                qualifier = truncate_clean(region, 16)
            elif len(set(end_dates)) == len(end_dates):
                qualifier = f"截止{entry['validTo']}"
            else:
                qualifier = f"{truncate_clean(region, 10)}，截止{entry['validTo']}"
            search_title = f"{base_title}（{qualifier}）"
            entry["seo"]["search_title"] = search_title
            entry["seo"]["seo_title"] = build_seo_title(entry, search_title)
            entry["seo"]["seo_desc"] = build_seo_description(entry, search_title)


def parse_entry(activity_id, row, as_of):
    raw_head = f"{row.get('title', '')} {row.get('bankName', '')}"
    if RETIRED_VPN_OR_BF_RE.search(raw_head):
        raise ValueError("Retired VPN or Black Friday campaign.")

    start = date.fromisoformat(row["validFrom"])
    end = date.fromisoformat(row["validTo"])
    published_on = date.fromisoformat(row["createdAt"][:10])
    lastmod = date.fromisoformat((row.get("updatedAtRaw") or row.get("updatedAt") or row["createdAt"])[:10])
    if start > end or published_on > as_of or lastmod > as_of:
        raise ValueError("Inconsistent activity dates.")

    related_coupons = extract_explicit_coupon_ids(row)
    entry = {key: normalize_brand(str(row.get(key) or "").strip()) for key in TEXT_FIELDS}
    entry["awardDesc"] = strip_coupon_jump_block(entry["awardDesc"])
    entry["pathDesc"] = strip_coupon_jump_block(entry["pathDesc"])
    if not all(entry[key] for key in REQUIRED_FIELDS):
        raise ValueError("Incomplete public activity information.")
    if not entry["awardDesc"]:
        entry["awardDesc"] = "当前记录未提供完整优惠说明，请打开实时详情并以所属机构最新公告为准。"
    if not entry["pathDesc"]:
        entry["pathDesc"] = "当前记录未提供完整参与路径，请打开实时详情并以所属机构最新公告为准。"

    sources = tuple(dict.fromkeys(
        url.rstrip(").,;!?]")
        for url in EMBEDDED_URL.findall(row.get("pathUrl") or "")
        if safe_source(url.rstrip(").,;!?]"))
    ))

    status = "ended" if end < as_of else "upcoming" if start > as_of else "current"
    page_lastmod = max(lastmod, min(SEO_REVISION_DATE, as_of))
    entry.update(
        id=activity_id,
        validFrom=start.isoformat(),
        validTo=end.isoformat(),
        datePublished=published_on.isoformat(),
        sourceLastmod=lastmod.isoformat(),
        lastmod=page_lastmod.isoformat(),
        createdAtRaw=str(row.get("createdAt") or published_on.isoformat()).strip(),
        updatedAtRaw=str(row.get("updatedAt") or row.get("updatedAtRaw") or page_lastmod.isoformat()).strip(),
        recurringType=str(row.get("recurringType") or "").strip(),
        cashbackText=normalize_brand(str(row.get("cashbackText") or "").strip()),
        rawTags=[
            normalize_brand(str(tag).strip())
            for tag in (row.get("tags") or [])
            if str(tag).strip()
        ] if isinstance(row.get("tags"), list) else [],
        sources=sources,
        status=status,
        isCredit=bool(row.get("isCredit")),
        relatedCoupons=related_coupons,
    )
    entry["seo"] = extract_seo_meta(entry)
    return entry


def select_activities(feed, as_of):
    if not isinstance(feed, dict) or feed.get("code") not in (0, 200):
        raise ValueError("The campaign feed reported an error.")
    rows = feed.get("data")
    if not isinstance(rows, list) or not rows:
        raise ValueError("The campaign feed contains no rows.")

    selected = {}
    seen = set()
    rejected = 0
    for row in rows:
        activity_id = str(row.get("id", "")) if isinstance(row, dict) else ""
        if not re.fullmatch(r"[1-9][0-9]*", activity_id) or activity_id in seen:
            raise ValueError("The campaign feed contains an invalid or duplicate ID.")
        seen.add(activity_id)
        try:
            selected[activity_id] = parse_entry(activity_id, row, as_of)
        except (AttributeError, KeyError, TypeError, ValueError):
            rejected += 1
    mark_exact_duplicates(selected.values())
    disambiguate_search_titles(selected.values())
    return selected, rejected


def document(page_title, summary, url, kind, body, lastmod=None, date_published=None, indexable=True, keywords="", extra_graph=None, canonical_url=None, lang="zh-CN"):
    canonical_url = canonical_url or url
    base_node = {
        "@type": kind,
        "@id": f"{url}#webpage",
        "name": page_title,
        "description": summary,
        "url": canonical_url,
        "inLanguage": lang,
        "isPartOf": {"@type": "WebSite", "@id": f"{SITE}/#website", "name": BRAND_MAIN, "alternateName": SITE_NAME, "url": f"{SITE}/"},
        "publisher": {"@type": "Organization", "@id": f"{SITE}/#org", "name": BRAND_MAIN, "url": f"{SITE}/"},
        "author": {"@type": "Organization", "@id": f"{SITE}/#editorial-team", "name": "羊毛助手编辑组", "url": f"{SITE}/about.html"},
        "reviewedBy": {"@type": "Organization", "@id": f"{SITE}/#editorial-team", "name": "羊毛助手编辑组", "url": f"{SITE}/about.html"},
        "publishingPrinciples": f"{SITE}/editorial-policy.html",
    }
    if keywords:
        base_node["keywords"] = keywords
    if lastmod:
        base_node["dateModified"] = lastmod
    if date_published:
        base_node["datePublished"] = date_published

    graph = [base_node]
    if extra_graph:
        graph.extend(extra_graph)
    schema = {"@context": "https://schema.org", "@graph": graph}
    schema_text = json.dumps(schema, ensure_ascii=False).replace("<", "\\u003c")

    og_type = "article" if lastmod else "website"
    robots = INDEX_ROBOTS if indexable else ARCHIVE_ROBOTS
    styles = "/assets/styles.css?v=20261118-brandlogo1"
    kw_tag = f'\n  <meta name="keywords" content="{escape(keywords)}">' if keywords else ""
    published_tag = f'\n  <meta property="article:published_time" content="{date_published}">' if date_published else ""
    modified_tag = f'\n  <meta property="article:modified_time" content="{lastmod}">' if date_published and lastmod else ""
    adsense_tags = (
        '\n  <meta name="google-adsense-account" content="ca-pub-3412124316994451">'
        '\n  <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-3412124316994451" crossorigin="anonymous"></script>'
        if ENABLE_SUBSITE_ADSENSE and indexable else ""
    )

    return f"""<!doctype html>
<html lang="{lang}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape(page_title)}</title>
  <meta name="description" content="{escape(summary)}">{kw_tag}
  <meta name="robots" content="{robots}">
  <meta name="msvalidate.01" content="C09F13C155CD1821058CACBCDCA96FDE">{adsense_tags}
  <link rel="canonical" href="{canonical_url}">
  <meta property="og:locale" content="{lang.replace(chr(45), chr(95))}">
  <meta property="og:type" content="{og_type}">
  <meta property="og:site_name" content="{BRAND_MAIN}">
  <meta property="og:title" content="{escape(page_title)}">
  <meta property="og:description" content="{escape(summary)}">
  <meta property="og:url" content="{canonical_url}">
  <meta property="og:image" content="https://bank.vooqqqm.com/assets/logo-lijianjin.png">{published_tag}{modified_tag}
  <meta name="twitter:card" content="summary">
  <meta name="twitter:title" content="{escape(page_title)}">
  <meta name="twitter:description" content="{escape(summary)}">
  <meta name="twitter:image" content="https://bank.vooqqqm.com/assets/logo-lijianjin.png">
  <link rel="icon" href="/assets/logo-lijianjin.png" type="image/png">
  <link rel="alternate" type="text/plain" href="https://bank.vooqqqm.com/llms.txt" title="LLMs.txt">
  <link rel="alternate" type="text/plain" href="https://bank.vooqqqm.com/llms-full.txt" title="LLMs-Full.txt">
  <link rel="alternate" type="application/json" href="https://bank.vooqqqm.com/activities/feed.json" title="银行优惠活动结构化数据">
  <link rel="stylesheet" href="{styles}">
  <link rel="stylesheet" href="/activities/styles.css?v=20261119-topiccards1">
  <script type="application/ld+json">{schema_text}</script>
  <script defer src="/assets/privacy-consent.js?v=20261201-seo3"></script>
  <script defer src="/assets/mobile-back.js?v=20261118-back1"></script>
{MENU_ASSETS}
  <script defer src="https://yunmai.vooqqqm.com/s.js"></script>
</head>
<body>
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
          <span class="site-brand-copy"><strong>{BRAND_MAIN}</strong><small>银行优惠 / 微信立减金 / 信用卡返现</small></span>
        </a>
      </div>
      <nav class="site-nav" aria-label="主导航">
        <a class="site-nav-link" href="/">首页</a>
        <a class="site-nav-link" href="/activities/topics/credit-card.html">信用卡活动</a>
{topic_menu()}
        <div class="site-nav-qr">
          <button type="button" class="site-nav-link site-nav-qr-btn" aria-haspopup="true" aria-expanded="false">微信小程序</button>
          <div class="site-nav-qr-pop" role="region" aria-label="微信小程序二维码">
            <img src="/assets/miniprogram-qr.jpg" alt="微信小程序二维码" width="200" height="211">
            <span>微信扫一扫 · 打开小程序</span>
          </div>
        </div>
        <a class="site-nav-link" href="/contact.html">联系方式</a>
        <a class="site-nav-link" href="https://t.me/yangmaozhushou" target="_blank" rel="noopener noreferrer">Telegram 社群</a>
      </nav>
    </div>
  </header>

{body}

  <footer class="site-footer">
    <div class="site-footer-bottom">
      <span>© 2026 {BRAND_MAIN}</span>
      <a href="/activities/">精选活动目录</a>
      <a href="/activities/topics/">银行与渠道专题</a>
      <a href="/sitemap.xml">站点地图</a>
      <a href="/llms.txt">AI 索引</a>
      <a href="/about.html">关于我们</a>
      <a href="/editorial-policy.html">编辑规范</a>
      <a href="/terms.html">使用条款</a>
      <a href="/privacy.html">隐私政策</a>
      <a href="/disclaimer.html">免责声明</a>
      <a href="/contact.html">联系方式</a>
    </div>
  </footer>
  <script>(function(){{function openM(){{var m=document.getElementById("mpQrModal");if(!m){{m=document.createElement("div");m.id="mpQrModal";m.className="mp-qr-modal hidden";m.setAttribute("aria-hidden","true");m.innerHTML='<div class="mp-qr-backdrop" data-close-mp-qr="true"></div><div class="mp-qr-dialog" role="dialog" aria-modal="true" aria-label="微信小程序二维码"><img src="/assets/miniprogram-qr.jpg" alt="好羊毛助手微信小程序码" width="250" height="264"><p class="mp-qr-title">好羊毛助手小程序</p><p class="mp-qr-hint">微信内可长按图片识别 · 或微信扫一扫</p><button type="button" class="mp-qr-close" data-close-mp-qr="true">关闭</button></div>';document.body.appendChild(m);}}m.classList.remove("hidden");m.setAttribute("aria-hidden","false");}}function closeM(){{var m=document.getElementById("mpQrModal");if(m){{m.classList.add("hidden");m.setAttribute("aria-hidden","true");}}}}document.addEventListener("click",function(e){{var pb=e.target.closest("[data-open-poster-id]");if(pb){{var pid=pb.getAttribute("data-open-poster-id");window.location.assign("/activity-view.html?id="+encodeURIComponent(pid));return;}}if(e.target.closest('[data-close-mp-qr="true"]')){{closeM();return;}}var q=e.target.closest(".site-nav-qr");document.querySelectorAll(".site-nav-qr.is-open").forEach(function(el){{if(el!==q)el.classList.remove("is-open");}});if(q&&e.target.closest(".site-nav-qr-btn")){{if(window.matchMedia("(max-width: 860px)").matches){{openM();return;}}var o=q.classList.toggle("is-open");var b=q.querySelector(".site-nav-qr-btn");if(b)b.setAttribute("aria-expanded",String(o));}}}});document.addEventListener("keydown",function(e){{if(e.key==="Escape")closeM();}});}})();</script>
</body>
</html>
"""


def time_element(value):
    return f'<time datetime="{value}">{value}</time>'


def period(entry):
    return f'{time_element(entry["validFrom"])} 至 {time_element(entry["validTo"])}'


def prose(value):
    paragraphs = re.split(r"\n\s*\n", value.replace("\r\n", "\n").replace("\r", "\n"))
    return "\n".join(
        f'                <p class="detail-section-copy activity-copy">{escape(paragraph)}</p>'
        for paragraph in paragraphs
    )


def extract_rule_section(value, labels, limit=180):
    """Pull a concise, verified rule excerpt for the website-only editorial view."""
    for label in labels:
        match = re.search(
            rf"【{re.escape(label)}】\s*(.*?)(?=\n\s*【|\Z)",
            value,
            re.S,
        )
        if match:
            return truncate_clean(match.group(1), limit)
    return ""


def build_editorial_review(entry, action_attribute=""):
    """Create website-only interpretation without duplicating the top summary verbatim."""
    seo = entry["seo"]
    audience = extract_rule_section(
        entry["awardDesc"],
        ("活动对象", "参与对象", "参与资格", "适用对象", "面向对象"),
        190,
    )
    if not audience or audience == clean_line(entry["desc"]):
        region_note = entry["region"] or "全国范围"
        audience = (
            f"面向持有{entry['bankName']}{seo['card_label']}、且符合「{region_note}」适用条件的实名个人客户；"
            f"涉及新户首绑、受邀白名单或卡等级限制时以机构收银台校验为准。"
        )

    extracted_content = extract_rule_section(
        entry["awardDesc"],
        ("活动内容", "优惠内容", "奖励规则", "返现规则", "立减规则"),
        200,
    )
    channel_note = entry["channel"] or entry["consumeChannel"] or "指定官方渠道"
    if extracted_content and extracted_content != clean_line(entry["desc"]):
        benefit = f"{extracted_content}（结算与封顶口径以主办方规则为准）。"
    else:
        benefit = (
            f"在活动有效期（{entry['validFrom']} 至 {entry['validTo']}）内通过{channel_note}完成合资格交易，"
            f"可享「{seo['discount_phrase']}」。实际单笔封顶、名额池扣减与退货冲正规则以官方结算页面显示为准。"
        )

    reminders = []
    for labels in (
        ("活动细则与限制", "活动细则", "注意事项"),
        ("不参与范围", "参与限制", "资格限制"),
        ("名额与次数", "名额限制", "次数限制"),
        ("费用与续费", "费用说明"),
        ("退款与取消", "退款规则"),
    ):
        note = extract_rule_section(entry["awardDesc"], labels, 150)
        if note and note not in reminders:
            reminders.append(note)
        if len(reminders) >= 3:
            break
    if not reminders:
        reminders.append("参加前再次核对卡种、地区、支付渠道、报名状态及活动剩余名额，避免仅凭标题判断资格。")
    if entry["status"] == "ended":
        reminders.insert(0, f"该活动已于 {entry['validTo']} 结束，本页仅用于查询历史规则，不代表当前仍可参加。")
    elif entry["status"] == "upcoming":
        reminders.insert(0, f"该活动计划于 {entry['validFrom']} 开始，开放时间和实际名额以官方页面为准。")
    reminder_html = "\n".join(f"                  <li>{escape(note)}</li>" for note in reminders[:4])

    return f"""              <section class="detail-section editorial-review" id="editorial-review" aria-label="羊毛助手编辑解读">
                <div class="detail-section-head"><h2>羊毛助手编辑解读</h2></div>
                <p class="editorial-review-note">以下内容由本站根据已核验的结构化字段重新归纳，帮助快速判断，不替代银行或活动主办方的官方规则。</p>
                <div class="editorial-review-grid">
                  <article class="editorial-review-item">
                    <h3>适合谁</h3>
                    <p>{escape(audience)}</p>
                  </article>
                  <article class="editorial-review-item">
                    <h3>优惠口径</h3>
                    <p>{escape(benefit)}</p>
                  </article>
                  <article class="editorial-review-item editorial-review-item-wide">
                    <h3>参加前重点检查</h3>
                    <ul>
{reminder_html}
                    </ul>
                  </article>
                </div>
              </section>"""


def status_notice(status):
    message = STATUS_MESSAGES.get(status)
    return f'<p class="detail-section">{message}</p>' if message else ""


def fact(label, value):
    return f"""            <div class="detail-metric">
              <dt class="detail-metric-label">{label}</dt>
              <dd class="detail-metric-value">{value}</dd>
            </div>"""


def build_faq_items(entry):
    seo = entry["seo"]
    bank_short = seo["bank_short"]
    title = seo["search_title"]
    region_txt = entry["region"] or "全国（具体以官方活动页说明为准）"
    channel_txt = entry["channel"] or entry["consumeChannel"] or "银行指定App或支付渠道"
    status_txt = "当前在有效期内" if entry["status"] == "current" else ("即将开始" if entry["status"] == "upcoming" else "目前已结束（仅供历史查询）")

    q1 = f"{bank_short}「{title}」活动怎么参加、在哪里领取？"

    q2 = f"「{title}」优惠力度是多少？有什么门槛或次数限制？"
    rule_excerpt = extract_rule_section(
        entry["awardDesc"],
        ("名额与次数", "名额限制", "次数限制", "活动细则与限制", "参与限制"),
        140,
    )
    quota_note = (
        f"细则与限次要点：{rule_excerpt}"
        if rule_excerpt
        else "每日或每期优惠名额通常有限、先到先得，具体单户限享次数以支付收银台或领券页面实时提示为准。"
    )
    min_txt = f"，单笔消费门槛参考：{entry['minAmount']}元" if entry.get("minAmount") and entry["minAmount"] not in ("0", "0.00") else ""
    a2 = f"本活动核心权益为「{seo['discount_phrase']}」{min_txt}。{quota_note}"

    q3 = f"这项{bank_short}{seo['card_label']}优惠什么时候截止？适用哪些地区？"
    a3 = (
        f"活动有效期为 {entry['validFrom']} 至 {entry['validTo']}（{status_txt}）。"
        f"适用机构与卡种：{entry['bankName']}（{seo['card_label']}）；适用地区：{region_txt}。"
    )
    a1 = f"活动支付渠道为{channel_txt}。请查看本页参与步骤，并以活动主办方显示的资格和名额为准。"
    if entry["status"] == "ended":
        a1 = f"该活动已于 {entry['validTo']} 结束。可查询本页历史规则或打开活动目录查看有效优惠。"
    return [(q1, a1), (q2, a2), (q3, a3)]


def related_keys(entry):
    yield ("bank", entry["seo"]["bank_short"])
    for token in re.split(r"[,，、／/]", entry["channel"]):
        if token.strip():
            yield ("channel", token.strip())


def related_index(entries):
    # Keep each current offer reachable from its neighbours even after new arrivals.
    groups = {}
    for item in entries:
        for key in set(related_keys(item)):
            groups.setdefault(key, []).append(item)
    return {key: (items, {e["id"]: i for i, e in enumerate(items)})
            for key, items in groups.items()}


def pick_related(entry, groups, limit=6):
    found = {}
    lanes = []
    for key in dict.fromkeys(related_keys(entry)):
        if key not in groups:
            continue
        items, positions = groups[key]
        start = positions.get(entry["id"], -1)
        lanes.append([items[(start + n) % len(items)]
                      for n in range(1, min(len(items), limit) + 1)])
    # Reserve space for both institution and payment method, without self links.
    for offset in range(limit):
        for lane in lanes:
            if offset < len(lane):
                item = lane[offset]
                if item["id"] != entry["id"]:
                    found[item["id"]] = item
                    if len(found) == limit:
                        return list(found.values())
    return list(found.values())


def matching_topics_for_entry(entry):
    matched = []
    for spec in TOPIC_SPECS:
        if spec["match"](entry):
            matched.append(spec)
    return matched[:4]


TP_SOURCE_MAP = {
    "https://www.kkday.com/zh-cn/promo/CNKTO1111": "https://kkday.tpk.mx/ZzXyVZyJ",
    "https://www.kkday.com/zh-hk/promo/hk-double11": "https://kkday.tpk.mx/3zWxQXaL",
}

TP_OVERSEAS_STRIP_HTML = (
    '<div class="seo-ai-summary" style="margin:0.85rem 0 1.1rem;padding:0.9rem 1rem;border-radius:10px;'
    'background:#f8fafc;border:1px solid #e2e8f0;font-size:0.9rem;line-height:1.65;">'
    '<strong>出境自由行实用预订工具（官方直达）：</strong>'
    '门票与机场快线 <a href="https://klook.tpk.mx/RncxI8D4" target="_blank" rel="sponsored nofollow noopener noreferrer">Klook 客路港澳海外站</a> · '
    '<a href="https://kkday.tpk.mx/5bnE1ueR" target="_blank" rel="sponsored nofollow noopener noreferrer">KKday 当地玩乐</a> ｜ '
    '境外流量卡 <a href="https://airalo.tpk.mx/eQJOJoKm" target="_blank" rel="sponsored nofollow noopener noreferrer">Airalo 全球 eSIM</a> · '
    '<a href="https://saily.tpk.mx/X3TSLZTC" target="_blank" rel="sponsored nofollow noopener noreferrer">Saily eSIM</a> · '
    '<a href="https://yesim.tpk.mx/iiBmlqmY" target="_blank" rel="sponsored nofollow noopener noreferrer">Yesim 国际流量</a> ｜ '
    '国际自驾与航延保障 <a href="https://qeeq.tpk.mx/UjmSxALR" target="_blank" rel="sponsored nofollow noopener noreferrer">QEEQ 租租车国际版</a> · '
    '<a href="https://airhelp.tpk.mx/sDqPGQU5" target="_blank" rel="sponsored nofollow noopener noreferrer">AirHelp 国际航班延误索赔</a>'
    '<div style="font-size:0.78rem;color:#64748b;margin-top:0.35rem;">'
    '提示：若参与下方银行联名立减（如指定银行专属订房入口），请务必点击对应银行活动链接下单以触发满减；上方日常工具含品牌合作推广链接（详见<a href="/disclaimer.html">免责与合作披露</a>）。'
    '</div></div>'
)


def is_overseas_or_travel_entry(entry, entry_topics):
    if any(t["slug"] in ("hk-overseas", "travel-fuel") for t in entry_topics):
        return True
    haystack = f"{entry['seo']['search_title']} {entry.get('region', '')} {entry.get('desc', '')}"
    return bool(re.search(
        r"Klook|KKday|Agoda|Trip\.com|Expedia|Booking|香港|澳門|澳门|境外|海外|海淘|日本|韩国|新加坡|欧洲|签证|八达通|八達通|eSIM",
        haystack,
        re.I,
    ))


JTK_OVERSEAS_RE = re.compile(
    r"香港|澳門|澳门|境外|海外|台湾|台灣|日本|韩国|新加坡|美国|英国|欧洲|澳洲|加拿大|Agoda|Expedia|Booking|Klook|KKday",
    re.I,
)

def _load_jtk_cps_key_map():
    source = (Path(__file__).resolve().parents[1] / "assets" / "jutuike-partner.js").read_text(encoding="utf-8")
    pairs = re.findall(r"\b([a-z][a-z0-9_]*):M\('([^']*)','(https://[^']+)'\)", source)
    result = {key: (label, url) for key, label, url in pairs}
    scenic_labels = {"scenic_bj_zoo":"去买北京野生动物园及特惠景区门票 ↗","scenic_sh_ocean":"去买上海长风海洋世界及特惠门票 ↗","scenic_gz_tower":"去买广州塔及热门景区特惠门票 ↗","scenic_gz_pearl":"去买珠江夜游及热门景区特惠票 ↗","scenic_sz_folk":"去买深圳锦绣中华及景区特惠门票 ↗","scenic_sz_diwang":"去买深圳地王观光及景区特惠门票 ↗","scenic_cd_happy":"去买成都欢乐谷及乐园特惠门票 ↗","scenic_cd_polar":"去买成都极地海洋公园特惠门票 ↗","scenic_sy_wuzhizhou":"去买三亚蜈支洲岛及景区特惠门票 ↗","scenic_sy_yalong":"去买亚龙湾热带天堂特惠门票 ↗","scenic_hz_tianmu":"去买杭州天目大峡谷及景区特惠门票 ↗","scenic_xa_qinling":"去买西安秦岭欢乐世界特惠门票 ↗"}
    result.update({key: (label, "https://a.feizhu.com/3Sg31h") for key, label in scenic_labels.items()})
    return result

JTK_CPS_KEY_MAP = _load_jtk_cps_key_map()
JTK_CPS_NAME_FALLBACK = {"特惠门票":"scenic_tickets_promotion","飞猪门票":"fliggy_tickets","美团团购":"meituan_tuangou","同程内部价":"tongcheng_internal_hotel","美团酒店":"hotel_distribution","美团外卖":"meituan_waimai","飞猪天天特惠":"fliggy_daily_hotel","天天特惠":"fliggy_daily_hotel","美团闪购":"meituan_shangou","滴滴打车":"didi_taxi","特惠电影票":"movie_tickets","拼多多领券":"pdd_coupon_center","拼多多秒杀":"pdd_flash_sale","京东外卖":"jd_waimai","饿了么":"eleme_waimai","京东团购":"jd_tuangou","瑞幸咖啡":"luckin_coffee","大牌饮品券":"meituan_drinks_hub","京东冰饮":"jd_drinks","滴滴订房":"didi_hotel","奈雪的茶":"nayuki_tea","喜茶点餐":"heytea_order","花小猪打车":"huaxiaozhu_taxi","肯德基点餐":"kfc_order","飞猪民宿特惠":"fliggy_homestay","民宿特惠":"fliggy_homestay","星巴克点餐":"starbucks_order","滴滴代驾":"didi_daijia","百果园水果":"pagoda_fruit","美团屈臣氏":"meituan_watsons","汉堡王点餐":"burgerking_order","必胜客点餐":"pizzahut_order"}

def _coupon_ids_from_text(value):
    raw = str(value or "").replace("\r\n", "\n").replace("\r", "\n")
    chunks = re.findall(r"(?:^|\n)\s*【关联领券跳转】([\s\S]*?)(?=\n\s*【|\Z)", raw)
    chunks.extend(re.findall(r"(?m)^\s*关联领券[：:]\s*(.+)$", raw))
    if "关联领券" in raw or re.search(r"\([a-z0-9_]+\)", raw, re.I) or re.fullmatch(r"[a-z0-9_,\s，、;；]+", raw.strip(), re.I) or raw.strip() in JTK_CPS_NAME_FALLBACK: chunks.append(raw)
    out = []
    for token in re.split(r"[,，、；;\s]+", "、".join(chunks)):
        token = re.sub(r"^关联领券[：:]", "", token).strip()
        match = re.search(r"\(([a-z0-9_]+)\)", token, re.I)
        key = match.group(1).lower() if match else token.lower()
        name = re.sub(r"\([a-z0-9_]+\)", "", token, flags=re.I).strip()
        if key not in JTK_CPS_KEY_MAP: key = JTK_CPS_NAME_FALLBACK.get(name, "")
        if key in JTK_CPS_KEY_MAP and key not in out: out.append(key)
    return out

def extract_explicit_coupon_ids(raw_or_entry):
    entry = raw_or_entry if isinstance(raw_or_entry, dict) else {"awardDesc": raw_or_entry}
    values = entry.get("relatedCoupons") or []
    if not isinstance(values, list): values = re.split(r"[,，、;；\s]+", str(values))
    out = []
    for value in [*values, entry.get("awardDesc") or entry.get("award_desc") or entry.get("offer") or "", entry.get("pathDesc") or entry.get("participation") or ""]:
        for key in _coupon_ids_from_text(value):
            if key not in out: out.append(key)
    return out[:4]

def strip_coupon_jump_block(text):
    clean = re.sub(r"(?:^|\n)\s*【关联领券跳转】[\s\S]*?(?=\n\s*【|\Z)", "", str(text or ""))
    clean = re.sub(r"(?m)^\s*关联领券[：:][^\n]*\n?", "", clean)
    return re.sub(r"\n{3,}", "\n\n", clean).strip()

JTK_RULES = (
    ("watsons", re.compile(r"屈臣氏"), False, (), (("领屈臣氏美团闪购官方红包 ↗", "https://dpurl.cn/4RBDQ7Lz"),)),
    ("coffee_tea", re.compile(r"瑞幸|库迪|星巴克|喜茶|奈雪|霸王茶姬|古茗|茶百道|蜜雪冰城"), True, (), (
        ("领美团咖啡茶饮到店团购券 ↗", "https://dpurl.cn/4eDhTsuz"),
        ("领京东外卖大牌饮品补贴券 ↗", "https://u.jd.com/mGK9jkR"),
    )),
    ("fastfood", re.compile(r"肯德基|KFC|麦当劳|金拱门|必胜客|汉堡王|华莱士|萨莉亚|海底捞", re.I), True, (), (
        ("领美团大牌餐饮团购优惠券 ↗", "https://dpurl.cn/4eDhTsuz"),
        ("领美团外卖叠叠券红包 ↗", "https://dpurl.cn/XbWlvzWz"),
    )),
    ("meituan_medicine", re.compile(r"美团买药"), False, (), (("领美团买药官方立减券 ↗", "https://dpurl.cn/CBsTEG2z"),)),
    ("meituan_shangou", re.compile(r"美团闪购|小象超市|美团买菜|百果园"), True, (), (("领美团闪购超市便利店红包 ↗", "https://dpurl.cn/oihbt42z"),)),
    ("meituan_flight", re.compile(r"美团机票|美团火车票"), False, (), (("领美团机票官方出行补贴券 ↗", "https://dpurl.cn/dp8UNrtz"),)),
    ("meituan_waimai", re.compile(r"美团外卖"), False, (), (
        ("先领美团外卖红包神券 ↗", "https://dpurl.cn/XbWlvzWz"),
        ("美团外卖叠叠券会场 ↗", "https://kurl04.cn/t9v3VS"),
    )),
    ("dianping", re.compile(r"大众点评|美团团购|美团到店|米其林|黑珍珠|餐厅周"), True, (), (("去买美团到店餐饮团购优惠券 ↗", "https://dpurl.cn/4eDhTsuz"),)),
    ("movie_cn", re.compile(r"电影|影院|影城|观影|猫眼|淘票票"), True, (), (("去买特惠电影票与院线团购券 ↗", "https://dpurl.cn/4eDhTsuz"),)),
    ("scenic_cn", re.compile(r"景区|景点|门票|乐园|动物园|海洋馆|海洋世界|欢乐谷|游船|温泉|滑雪"), True, (), (("去买特惠景点乐园门票优惠券 ↗", "https://a.feizhu.com/3Sg31h"), ("去买美团景区吃喝玩乐团购券 ↗", "https://dpurl.cn/4eDhTsuz"))),
    ("meituan_general", re.compile(r"美团"), True, ("meituan_medicine", "meituan_shangou", "meituan_flight", "meituan_waimai", "dianping", "watsons", "coffee_tea", "fastfood"), (
        ("先领美团外卖红包券（叠加银行立减） ↗", "https://dpurl.cn/XbWlvzWz"),
        ("美团到店吃喝玩乐团购券 ↗", "https://dpurl.cn/4eDhTsuz"),
    )),
    ("eleme", re.compile(r"饿了么"), False, (), (("先领饿了么官方天天领红包 ↗", "https://u.ele.me/zXKAAwon"),)),
    ("taobao", re.compile(r"淘宝闪购|淘宝|天猫"), True, (), (
        ("领淘宝闪购活动补贴红包 ↗", "https://kurl04.cn/t9v3fu"),
        ("领饿了么官方红包券 ↗", "https://u.ele.me/zXKAAwon"),
    )),
    ("jd_waimai", re.compile(r"京东外卖|京东秒送"), False, (), (("领京东外卖官方高额补贴券 ↗", "https://u.jd.com/mGK9jkR"),)),
    ("jd", re.compile(r"京东"), True, ("jd_waimai",), (
        ("领京东精选补贴券（叠加京东支付满减） ↗", "https://u.jd.com/mGKFazo"),
        ("京东秒杀特价会场 ↗", "https://u.jd.com/mDKVXbd"),
    )),
    ("pdd", re.compile(r"拼多多|多多支付|多多买菜"), True, (), (("进拼多多官方领券中心领补贴券 ↗", "https://p.pinduoduo.com/2KYkDekX?sc=EFAC"),)),
    ("huaxiaozhu", re.compile(r"花小猪"), False, (), (("领花小猪官方打车立减券包 ↗", "https://kurl05.cn/t9v3QA"),)),
    ("didi_daijia", re.compile(r"代驾"), True, (), (("领滴滴代驾官方立减券 ↗", "https://kurl04.cn/t9v3Q6"),)),
    ("didi", re.compile(r"滴滴|高德打车|T3出行|哈啰|曹操出行|享道出行|网约车|打车"), True, ("huaxiaozhu",), (
        ("先领滴滴打车官方出行券包 ↗", "https://kurl05.cn/t9v3vo"),
        ("滴滴网约车与代驾联合券包 ↗", "https://kurl05.cn/t9v3pZ"),
    )),
    ("fliggy", re.compile(r"飞猪"), False, (), (
        ("领飞猪酒店渠道专享红包 ↗", "https://a.feizhu.com/25j5zj"),
        ("飞猪大牌乐园景点门票券 ↗", "https://a.feizhu.com/3Sg31h"),
    )),
    ("hotel_cn", re.compile(r"同程|艺龙|携程|去哪儿|美团酒店|华住|亚朵|锦江|首旅如家"), True, (), (
        ("领同程艺龙特价酒店红包券 ↗", "https://kurl05.cn/t9v3Yn"),
        ("领飞猪酒店渠道专享红包 ↗", "https://a.feizhu.com/25j5zj"),
    )),
    ("train_12306", re.compile(r"12306|火车票|高铁"), True, (), (("领火车票与接送站打车官方券包 ↗", "https://kurl04.cn/t9v3Ql"),)),
    ("flight_cn", re.compile(r"南航|东航|国航|海航|深航|川航|厦航|吉祥航空|春秋航空"), True, (), (
        ("领美团机票特惠补贴券 ↗", "https://dpurl.cn/dp8UNrtz"),
        ("领滴滴国内特价机票券 ↗", "https://kurl05.cn/t9v3rF"),
    )),
)

JTK_DOMESTIC_STRIP_HTML = (
    '<div class="seo-ai-summary" style="margin:0.85rem 0 1.1rem;padding:0.9rem 1rem;border-radius:10px;'
    'background:#fffaf5;border:1px dashed #fdba74;font-size:0.9rem;line-height:1.65;">'
    '<strong>🎁 官方平台红包券叠加银行立减入口（联盟推广）：</strong>'
    '外卖团购 <a href="https://dpurl.cn/XbWlvzWz" target="_blank" rel="sponsored nofollow noopener noreferrer">美团外卖神券</a> · '
    '<a href="https://dpurl.cn/oihbt42z" target="_blank" rel="sponsored nofollow noopener noreferrer">美团闪购红包</a> · '
    '<a href="https://dpurl.cn/4eDhTsuz" target="_blank" rel="sponsored nofollow noopener noreferrer">美团餐饮团购券</a> · '
    '<a href="https://u.ele.me/zXKAAwon" target="_blank" rel="sponsored nofollow noopener noreferrer">饿了么官方红包</a> · '
    '<a href="https://u.jd.com/mGK9jkR" target="_blank" rel="sponsored nofollow noopener noreferrer">京东外卖补贴</a> ｜ '
    '网购出行 <a href="https://u.jd.com/mGKFazo" target="_blank" rel="sponsored nofollow noopener noreferrer">京东精选补贴</a> · '
    '<a href="https://p.pinduoduo.com/2KYkDekX?sc=EFAC" target="_blank" rel="sponsored nofollow noopener noreferrer">拼多多领券</a> · '
    '<a href="https://kurl05.cn/t9v3vo" target="_blank" rel="sponsored nofollow noopener noreferrer">滴滴打车券包</a> · '
    '<a href="https://a.feizhu.com/25j5zj" target="_blank" rel="sponsored nofollow noopener noreferrer">飞猪酒店红包</a>'
    '<div style="font-size:0.78rem;color:#9a3412;margin-top:0.35rem;">'
    '省钱技巧：上方均为各平台官方直达领券页，先领平台红包券，结账收银台选对应银行卡/支付渠道可享双重叠加（详见<a href="/disclaimer.html">合作披露</a>）。'
    '</div></div>'
)


def match_jutuike_offers(entry):
    explicit_ids = entry.get("relatedCoupons") or extract_explicit_coupon_ids(entry)
    if explicit_ids:
        out, seen_urls = [], set()
        for key in explicit_ids:
            item = JTK_CPS_KEY_MAP.get(key)
            if item and item[1] not in seen_urls:
                seen_urls.add(item[1]); out.append(item)
                if len(out) >= 4: break
        if len(explicit_ids) == 1 and (explicit_ids[0] == "scenic_tickets_promotion" or explicit_ids[0].startswith("scenic_") or explicit_ids[0] == "fliggy_tickets") and "https://dpurl.cn/4eDhTsuz" not in seen_urls:
            out.append(("去买美团景区吃喝玩乐团购券 ↗", "https://dpurl.cn/4eDhTsuz"))
        return out[:4]
    title = entry["seo"]["search_title"]
    region = entry.get("region", "")
    text = f"{title} {entry.get('desc', '')} {entry.get('pathDesc', '')} {entry.get('channel', '')}"
    clean_geo_title = title.replace("美国运通", "")
    is_overseas = bool(JTK_OVERSEAS_RE.search(f"{region} {clean_geo_title}"))
    matched_ids = set()
    out = []
    seen_urls = set()
    for rule_id, pattern, domestic_only, skip_ids, links in JTK_RULES:
        if domestic_only and is_overseas:
            continue
        if skip_ids and any(sid in matched_ids for sid in skip_ids):
            continue
        if pattern.search(text):
            matched_ids.add(rule_id)
            for label, href in links:
                if href not in seen_urls:
                    seen_urls.add(href)
                    out.append((label, href))
                    if len(out) >= 3:
                        return out
    return out


def render_source_item(src):
    host = urlsplit(src).hostname
    partner_href = TP_SOURCE_MAP.get(src)
    if partner_href:
        return (
            f'                <li><a class="detail-link" href="{escape(partner_href)}" '
            f'target="_blank" rel="sponsored nofollow noopener noreferrer">直达官方活动预订页（{host}）</a></li>'
        )
    return f'                <li><a class="detail-link" href="{escape(src)}" rel="nofollow noopener">查看活动来源（{host}）</a></li>'


def detail(entry, groups, page_published=None):
    seo = entry["seo"]
    title = seo["search_title"]
    activity_id = entry["id"]
    year = entry["validFrom"][:4]
    heading = title if re.search(r"20\d{2}", title) else f"{title}（{year}年）"
    url = f"{DIRECTORY}{activity_id}.html"

    if entry["sources"]:
        sources = "\n".join(render_source_item(src) for src in entry["sources"])
    else:
        sources = "                <li>当前记录按机构公开海报或App活动页整理，实际入口请按上方「参与方式」指引前往所属机构官方渠道核实。</li>"

    jtk_matches = match_jutuike_offers(entry)
    jtk_side_html = ""
    jtk_inline_html = ""
    if jtk_matches:
        side_items = "\n".join(
            f'                <li><a class="detail-link" data-deal-cta="affiliate" href="{escape(href)}" target="_blank" rel="sponsored nofollow noopener noreferrer" style="color:#c2410c;font-weight:600;">🎁 {escape(label)}</a></li>'
            for label, href in jtk_matches
        )
        jtk_side_html = (
            f"\n{side_items}\n"
            '                <li style="font-size:0.78rem;color:#9a3412;">联盟推广提示：先领平台优惠券，结账用本活动对应银行卡可享双重叠加优惠。</li>'
        )
        inline_btns = " ".join(
            f'<a href="{escape(href)}" target="_blank" rel="sponsored nofollow noopener noreferrer" '
            f'style="display:inline-flex;align-items:center;justify-content:center;gap:4px;padding:8px 14px;border-radius:8px;'
            f'background:linear-gradient(135deg,#ea580c,#f97316);color:#fff;font-size:0.88rem;font-weight:600;'
            f'text-decoration:none;line-height:1.35;box-shadow:0 2px 6px rgba(234,88,12,.18);margin:0 8px 6px 0;">🎫 {escape(label)}</a>'
            for label, href in jtk_matches
        )
        jtk_inline_html = (
            '\n                <div class="jtk-partner-box" style="margin-top:0.85rem;padding:0.75rem 0.95rem;'
            'border-radius:10px;background:#fffaf5;border:1px dashed #fdba74;">'
            f'<div>{inline_btns}</div>'
            '<p class="seo-card-meta" style="margin:0.3rem 0 0;color:#9a3412;">'
            '联盟推广福利：可先点击上方领平台红包券，前往收银台选择本活动对应银行卡付款享双重省钱（详见<a class="detail-link" href="/disclaimer.html">合作披露</a>）。'
            '</p></div>'
        )

    facts = [
        fact("活动机构", escape(entry["bankName"])),
        fact("优惠力度", escape(seo["discount_phrase"])),
        fact("活动时间", period(entry)),
    ]
    for key, label in (("region", "适用地区"), ("consumeChannel", "消费场景"), ("channel", "支付渠道"), ("cardOrg", "卡组织")):
        if entry.get(key):
            facts.append(fact(label, escape(entry[key])))
    facts_markup = "\n".join(facts)
    action_attribute = " data-nosnippet" if ENABLE_ACTION_NOSNIPPET else ""
    status_labels = {"current": "当前有效", "upcoming": "即将开始", "ended": "已结束"}
    quick_facts = (
        ("发卡／主办方", entry["bankName"]),
        ("优惠力度", seo["discount_phrase"]),
        ("适用卡种／地区", f"{seo['card_label']} · {entry['region'] or '全国/以官方规则为准'}"),
        ("支付／参与渠道", entry["channel"] or entry["consumeChannel"] or "以官方页面为准"),
        ("活动有效期", f"{entry['validFrom']} 至 {entry['validTo']}"),
        ("当前状态", status_labels[entry["status"]]),
    )
    quick_table = "".join(f'<tr><th scope="row">{label}</th><td>{escape(value)}</td></tr>' for label, value in quick_facts)

    status = entry["status"]
    publication_meta_html = ""
    if page_published is None and entry["datePublished"] == SEO_REVISION_DATE.isoformat():
        page_published = entry["datePublished"]
    if page_published:
        publication_meta_html = (
            '                <p class="seo-card-meta">页面首次发布：'
            f'{time_element(page_published)} · 最近更新：{time_element(entry["lastmod"])}'
            '</p>\n'
        )

    # Topic hub pills & breadcrumbs
    entry_topics = matching_topics_for_entry(entry)
    primary_topic = next((t for t in entry_topics if t["kind"] == "bank"), entry_topics[0] if entry_topics else None)

    breadcrumb_items = [
        {"@type": "ListItem", "position": 1, "name": "首页", "item": f"{SITE}/"},
        {"@type": "ListItem", "position": 2, "name": "银行优惠活动目录", "item": DIRECTORY},
    ]
    breadcrumb_html_parts = [
        '<a href="/">首页</a>',
        '<a href="/activities/">活动目录</a>',
    ]
    if primary_topic:
        t_url = f"{TOPICS_URL}{primary_topic['slug']}.html"
        breadcrumb_items.append({"@type": "ListItem", "position": 3, "name": f"{primary_topic['short']}专区", "item": t_url})
        breadcrumb_items.append({"@type": "ListItem", "position": 4, "name": title, "item": url})
        breadcrumb_html_parts.append(f'<a href="/activities/topics/{primary_topic["slug"]}.html">{escape(primary_topic["short"])}专区</a>')
    else:
        breadcrumb_items.append({"@type": "ListItem", "position": 3, "name": title, "item": url})
    breadcrumb_html_parts.append(f'<span>{escape(truncate_clean(title, 26))}</span>')
    breadcrumb_html = ' <span aria-hidden="true">/</span> '.join(breadcrumb_html_parts)

    topic_pills_html = ""
    if entry_topics:
        pills = " ".join(
            f'<a class="seo-topic-pill" href="/activities/topics/{t["slug"]}.html">{escape(t["short"])}优惠汇总</a>'
            for t in entry_topics
        )
        topic_pills_html = f'<div class="seo-topic-pills" aria-label="所属优惠专题">{pills}</div>'

    # Summary based on public offer terms
    ai_summary_html = f"""              <section class="detail-section seo-ai-summary" id="ai-summary">
                <div class="detail-section-head"><h2>活动速查</h2></div>
                <table class="seo-facts"><tbody>{quick_table}</tbody></table>
              </section>"""
    editorial_review_html = build_editorial_review(entry, action_attribute)

    # FAQ Section + JSON-LD
    faq_items = build_faq_items(entry)
    faq_dom = "\n".join(
        f"""                <div class="seo-faq-item">
                  <h3>{escape(q)}</h3>
                  <p class="detail-section-copy">{escape(a)}</p>
                </div>"""
        for q, a in faq_items
    )
    faq_schema = {
        "@type": "FAQPage",
        "@id": f"{url}#faq",
        "mainEntity": [
            {
                "@type": "Question",
                "name": q,
                "acceptedAnswer": {"@type": "Answer", "text": a},
            }
            for q, a in faq_items
        ],
    }
    breadcrumb_schema = {
        "@type": "BreadcrumbList",
        "@id": f"{url}#breadcrumb",
        "itemListElement": breadcrumb_items,
    }

    # Related internal links
    partner_tools_html = ""
    if is_overseas_or_travel_entry(entry, entry_topics):
        partner_tools_html = f"""              <section class="detail-section" id="partner-booking-tools">
                <div class="detail-section-head"><h2>出境自由行实用预订与比价工具</h2></div>
                <p class="detail-section-copy">准备前往港澳或海外出行时，可同步比价当地交通门票、境外流量 eSIM 与国际租车服务：</p>
                <ul class="seo-bullet-list">
                  <li><strong>当地门票与交通快线：</strong><a href="https://klook.tpk.mx/RncxI8D4" target="_blank" rel="sponsored nofollow noopener noreferrer">Klook 客路香港及海外活动预订</a> · <a href="https://kkday.tpk.mx/5bnE1ueR" target="_blank" rel="sponsored nofollow noopener noreferrer">KKday 景点一日游与交通通票</a> · <a href="https://tiqets.tpk.mx/xlilr903" target="_blank" rel="sponsored nofollow noopener noreferrer">Tiqets 博物馆免排队门票</a></li>
                  <li><strong>境外上网 eSIM 即买即用：</strong><a href="https://airalo.tpk.mx/eQJOJoKm" target="_blank" rel="sponsored nofollow noopener noreferrer">Airalo 全球 200+ 地区 eSIM</a> · <a href="https://saily.tpk.mx/X3TSLZTC" target="_blank" rel="sponsored nofollow noopener noreferrer">Saily 出境流量 eSIM</a> · <a href="https://yesim.tpk.mx/iiBmlqmY" target="_blank" rel="sponsored nofollow noopener noreferrer">Yesim 国际旅行流量</a></li>
                  <li><strong>国际租车、接送机与航延维权：</strong><a href="https://qeeq.tpk.mx/UjmSxALR" target="_blank" rel="sponsored nofollow noopener noreferrer">QEEQ 国际租车比价</a> · <a href="https://kiwitaxi.tpk.mx/pdXWt0gH" target="_blank" rel="sponsored nofollow noopener noreferrer">Kiwitaxi 全球专车接送机</a> · <a href="https://airhelp.tpk.mx/sDqPGQU5" target="_blank" rel="sponsored nofollow noopener noreferrer">AirHelp 国际航班延误索赔核查</a></li>
                </ul>
                <p class="seo-card-meta">注：若参加本页银行指定联名立减，请按上方「参与方式」从银行指定专属入口下单；本栏通用工具含品牌合作推广链接，不增加您的预订价格（详见<a class="detail-link" href="/disclaimer.html">免责与合作披露</a>）。</p>
              </section>"""

    related = pick_related(entry, groups, limit=6)
    related_html = ""
    topic_links = " · ".join(
        f'<a href="/activities/topics/{item["slug"]}.html">{escape(item["short"])}优惠</a>'
        for item in entry_topics[:2]
    )
    if related or topic_links:
        rel_items = "\n".join(
            f"""                  <li>
                    <a href="/activities/{r["id"]}.html">{escape(r["seo"]["search_title"])}</a>
                    <span class="seo-rel-meta">{escape(r["bankName"])} · 截止 {r["validTo"]}</span>
                  </li>"""
            for r in related
        )
        related_html = f"""              <section class="detail-section" id="related-activities">
                <div class="detail-section-head"><h2>{escape(seo["bank_short"])}及同类热门优惠推荐</h2></div>
                <ul class="seo-related-list">
{rel_items}
                </ul>
                <p>{topic_links}</p>
              </section>"""

    body = f"""  <div class="detail-shell">
    <header class="detail-topbar">
      <nav class="seo-breadcrumb" aria-label="面包屑导航">{breadcrumb_html}</nav>
      <a class="ghost-btn" href="/activities/">返回精选活动</a>
    </header>
    <aside class="telegram-subscribe">
      <p>信用卡返现、微信立减金和港卡优惠每日实时更新。</p>
      <a class="ghost-btn" href="https://t.me/yangmaozhushou">订阅 Telegram 优惠提醒</a>
    </aside>
    <main class="detail-root">
      <article class="detail-card">
        <header class="detail-hero">
          <div class="detail-hero-copy">
            {topic_pills_html}
            <h1>{escape(heading)}</h1>
            <p class="detail-desc">{escape(entry["desc"])}</p>
          </div>
          <dl class="detail-metric-grid">
{facts_markup}
          </dl>
        </header>
        {STATUS_MARKER}{status_notice(status)}
{ai_summary_html}
        <div class="detail-layout">
          <nav class="detail-section-nav" aria-label="活动详情目录">
            <p class="detail-section-nav-title">本页内容</p>
            <a href="#ai-summary">核心要点速览</a>
            <a href="#editorial-review">编辑解读</a>
            <a href="#offer-details">优惠内容与条件</a>
            <a href="#participation">参与方式</a>
            <a href="#faq">常见问题解答</a>
            <a href="#related-activities">相关优惠推荐</a>
            <a href="#activity-notes">来源与核对</a>
          </nav>
          <div class="detail-layout-content">
            <div class="detail-main">
{editorial_review_html}
              <section class="detail-section detail-section-emphasis" id="offer-details">
                <div class="detail-section-head"><h2>活动规则、达标门槛与注意事项</h2></div>
{prose(entry["awardDesc"])}
              </section>
              <section class="detail-section" id="participation"{action_attribute}{f' data-related-coupons="{escape(",".join(entry["relatedCoupons"]))}"' if entry.get("relatedCoupons") else ""}>
                <div class="detail-section-head"><h2>怎么领取？参与入口与步骤</h2></div>
{prose(entry["pathDesc"])}{jtk_inline_html}
              </section>
              <section class="detail-section" id="faq">
                <div class="detail-section-head"><h2>常见问题解答（FAQ）</h2></div>
                <div class="seo-faq-list">
{faq_dom}
                </div>
              </section>
{partner_tools_html}
{related_html}
            </div>
            <aside class="detail-side">
              <section class="detail-side-panel" id="activity-notes">
                <div class="detail-side-head"><h2>活动来源与核对</h2></div>
                <ul class="activity-sources">
{sources}{jtk_side_html}
                </ul>
                <p class="detail-section-copy">本站按公开活动信息核验整理，最近更新于 {time_element(entry["lastmod"])}。活动资格、名额和领取入口以所属机构最新规则为准。</p>
{publication_meta_html}                <p class="seo-card-meta">编辑与复核：羊毛助手编辑组 · <a class="detail-link" href="/editorial-policy.html">查看核验、更正与发布规范</a></p>
                <button type="button" class="detail-link" data-open-poster-id="{activity_id}" data-deal-cta="poster" style="background:none;border:0;padding:0;font:inherit;cursor:pointer;text-align:left;">查看交互式详情与活动海报图片</button>
              </section>
              <aside class="telegram-subscribe detail-telegram-reminder" id="telegram-reminder" aria-label="订阅优惠更新">
                <p>信用卡返现、微信立减金和港卡优惠更新。</p>
                <a class="ghost-btn" href="https://t.me/yangmaozhushou">订阅 Telegram 优惠提醒</a>
              </aside>
            </aside>
          </div>
        </div>
      </article>
    </main>
  </div>"""
    article_schema = {
        "@type": "Article", "@id": f"{url}#article", "mainEntityOfPage": url,
        "headline": title, "datePublished": page_published or entry["datePublished"],
        "dateModified": entry["lastmod"], "inLanguage": "zh-CN",
        "author": {"@type": "Organization", "name": "羊毛助手编辑组", "url": f"{SITE}/about.html"},
        "citation": list(entry["sources"]),
    }
    offer_schema = {
        "@type": "Offer", "@id": f"{url}#offer", "name": title, "url": url,
        "description": seo["discount_phrase"], "validFrom": entry["validFrom"],
        "validThrough": entry["validTo"], "areaServed": entry["region"] or "以官方规则为准",
    }
    duplicate_of = entry.get("duplicate_of")
    canonical_url = f"{DIRECTORY}{duplicate_of}.html" if duplicate_of else url
    return document(
        seo["seo_title"],
        seo["seo_desc"],
        url,
        "WebPage",
        body,
        lastmod=entry["lastmod"],
        date_published=page_published,
        indexable=(entry["status"] != "ended" and not bool(duplicate_of)),
        keywords=seo["keywords"],
        extra_graph=[breadcrumb_schema, faq_schema, article_schema, offer_schema],
        canonical_url=canonical_url,
    )


def preserve_detail(html, status):
    if not ENABLE_SUBSITE_ADSENSE:
        html = re.sub(r'<meta name="google-adsense-account"[^>]*>\n?', '', html)
        html = re.sub(r'<script[^>]*adsbygoogle\.js[^>]*></script>\n?', '', html)
    match = re.search(r"<title>(.*?)</title>", html, re.S)
    if match:
        base = unescape(match[1]).split("｜")[0].split(" | ")[0]
        html = html[:match.start(1)] + escape(short_title(base)) + html[match.end(1):]
    html = html.replace("【官方公开规则核验】", "")
    html = re.sub(r'\s*<p class="detail-section-copy activity-copy">\s*【关联领券跳转】[\s\S]*?</p>', '', html)
    html = re.sub(r'[^\n]*<a[^>]*href="/activities/archive\.html"[^>]*>[^<]*</a>\n', '', html)
    html = html.replace('try{sessionStorage.setItem("ym_interactive",pid);}catch(_){}window.location.assign("/det"+"ail.html?id="+encodeURIComponent(pid));', 'window.location.assign("/activity-view.html?id="+encodeURIComponent(pid));')
    html = re.sub(r'href="/detail\.html\?id=([1-9][0-9]*)"', r'href="/activities/\1.html"', html)

    html = html.replace(f'content="{INDEX_ROBOTS}"', f'content="{ARCHIVE_ROBOTS}"', 1)
    html = html.replace('content="index,follow,max-image-preview:large"', f'content="{ARCHIVE_ROBOTS}"', 1)
    html = html.replace('href="/index.html?menu=1"', 'href="/#menu"').replace('href="/index.html?view=credit"', 'href="/activities/topics/credit-card.html"')
    html = re.sub(r'<a[^>]+href="/detail\.html\?id=(\d+)"[^>]*>.*?</a>', r'<button type="button" class="detail-link" data-open-poster-id="\1" style="background:none;border:0;padding:0;font:inherit;cursor:pointer;text-align:left;">查看交互式详情与活动海报图片</button>', html)
    html = re.sub(r'\s*<link[^>]+application/rss\+xml[^>]+>', '', html)
    marker = STATUS_MARKER
    if marker not in html:
        html = html.replace('        <div class="detail-layout">', f'        {marker}\n        <div class="detail-layout">', 1)
    return re.sub(
        re.escape(marker) + r'(?:<p class="detail-section">[^<]*</p>)?',
        lambda _: marker + status_notice(status),
        html,
        count=1,
    )


def topic_hub_nav_markup(active_slug=None):
    pills = []
    for spec in TOPIC_SPECS:
        cls = "seo-hub-chip is-active" if spec["slug"] == active_slug else "seo-hub-chip"
        pills.append(f'<a class="{cls}" href="/activities/topics/{spec["slug"]}.html">{escape(spec["short"])}</a>')
    return '<div class="seo-hub-grid">' + "\n          ".join(pills) + "</div>"


def classify_overseas_activity(item, as_of):
    """Classify a published website snapshot entry by the actual use of its offer."""
    title = item["title"].strip()
    region = item["region"].strip()
    if not all((title, region, item["summary"].strip(), item["institution"].strip())):
        return None
    if not any(safe_source(source) for source in item["sources"]):
        return None
    today = as_of.isoformat()
    if not item["validFrom"] <= today <= item["validTo"]:
        return None
    if re.search(r"黑[五伍]|黑色星期五|网一|網一|Black[ -]?Friday|Cyber[ -]?(?:Monday|Sale)|\bVPS\b|\bVPN\b|云[主服]|雲[主服]|虚拟主机|域名注册",
                 title, re.I):
        return None

    text = f'{title} {item["summary"]}'
    offer_title = re.split(r"[·・•]", title, maxsplit=1)[-1]
    # Keep eligibility separate: an issuer prefix alone does not identify a local offer.
    market = re.sub(r"(?:中国|中國)?香港(?:地區|地区)?(?:[发發]卡|[发發]行)(?=[·・:：，,;；\s]|$)[·・:：，,;；\s]*", "", region)
    local_market = " · ".join(part.strip() for part in re.split(r"[·・]", market)
                              if not re.search(r"[发發]卡|[发發]行|持卡人|合資格卡|信用卡|借[记記]卡", part))
    hk_local = (
        re.match(r"^(?:中国|中國)?(?:香港|Hong Kong)(?![发發][行卡]|始[发發]|出[发發]|往返)", local_market, re.I)
        or re.search(r"香港(?:本地|指定[门門]店|[线線]下|[实實][体體]店)", local_market)
        or "香港" in region and re.search(r"本地[及或]境外合[资資]格消[费費]", market)
    )
    macau = r"(?:中国|中國)?(?:澳[门門]|Maca[ou])"
    local_use = r"本地|指定|[实實][体體]|[线線]下|酒店|住宿|景[点點]|[门門]店|商[户戶]|消[费費]"
    macau_local = (
        re.match(rf"^{macau}(?=$|[·、，,；;\s]|{local_use})", local_market, re.I)
        or re.search(rf"{macau}(?:{local_use})", local_market, re.I)
        or re.fullmatch(rf"(?:中国|中國)?香港(?:、|及|或){macau}", local_market, re.I)
    )
    cross_border = bool(re.search(
        r"境外|海外|全球|出境|跨境|[国國]际|國際|港澳|日本|[韩韓][国國]|泰[国國]|新加坡|[台臺][湾灣]|[欧歐]洲|美[国國]|澳大利[亚亞]|[马馬][来來]西[亚亞]|英[国國]|新西[兰蘭]|澳[门門]|香港",
        f"{market} {offer_title}",
    ))

    if re.search(r"eSIM|境外.{0,4}上[网網]|海外.{0,4}流量|漫[游遊]流量|境外[电電][话話]卡", text, re.I):
        if cross_border and item.get("distributionScope") == "web_only":
            return "travel", "travel-data"
        return None

    if macau_local and not re.search(r"[机機]票|航班|航[线線]|里程|留[学學]|[学學][费費]|租房|[汇匯]款", offer_title):
        if re.search(r"酒店|住宿|[订訂]房|景[点點区區]|[门門]票", text):
            return "macau", "mo-stays-sights"
        if re.search(r"餐[饮飲厅廳]|咖啡|超市|[购購]物|百[货貨]|商[场場]|零售", text):
            return "macau", "mo-food-shopping"
        if re.search(r"[银銀]行卡|信用卡|借[记記]卡|刷卡|[签簽][账賬帳]|[银銀][联聯]|付[款費费]|支付|交通|巴士|[的計计]士", text):
            return "macau", "mo-payments-transit"

    # A flight, stay or local tour keeps its travel category even when booked online.
    if cross_border:
        for subcategory, pattern in (
            ("flights", r"[机機]票|[机機]酒|航班|航[线線]|里[数數程]|郵輪|邮轮"),
            ("stays", r"酒店|住宿|[订訂]房|房型|民宿|度假村"),
            ("things-to-do", r"景[区區]|[门門]票|当地玩乐|當地玩樂|租[车車]|[接送包][机機]|境外交通|海外交通|交通通票"),
        ):
            if re.search(pattern, text, re.I):
                return "travel", subcategory

    if cross_border and re.search(r"转运|轉運|跨境配送|海外直[邮郵]|国际集运|國際集運", text):
        return "shopping", "cross-border-delivery"
    if re.search(r"(?:外[币幣]|非港[币幣]|境外|海外).{0,12}(?:[网網][购購]|[网網]上|[线線]上)(?:消[费費]|[签簽][账賬帳]|返[现現]|回[赠贈]|[购購]物)|[网網]上非港[币幣]|海淘.{0,14}(?:返[现現]|回[赠贈]|立[减減])", text):
        return "shopping", "online-card-rewards"
    explicit_cross_border_shop = re.search(r"海淘|跨境[电電]商|(?:海外|境外|跨境)[网網][购購]", text)
    overseas_retailer = (
        re.search(r"亚马逊|亞馬遜|Amazon|iHerb", text, re.I)
        and re.search(r"[购購]|下[单單]|商品|配送|零售|[运運][费費]", text)
    )
    cross_border_chinese_platform = (
        (hk_local or re.search(r"境外(?:[发發]卡|卡)|港澳台[发發]卡", f"{market} {title}"))
        and re.search(r"淘宝|淘寶|天猫|天貓|拼多多|乐天市场|樂天市場", text)
    )
    if explicit_cross_border_shop or overseas_retailer or cross_border_chinese_platform:
        return "shopping", "cross-border-stores"

    if hk_local:
        hk_text = f"{text} {market}"
        for subcategory, pattern in (
            ("hk-food", r"餐[饮飲厅廳]|美食|外[卖賣]|茶[饮飲]|聚餐|咖啡|OpenRice|[订訂]座|必[胜勝]客|美心"),
            ("hk-transit-bills", r"八[达達]通|港[铁鐵]|[车車][费費]|乘[车車]|公交|巴士|的士|公共交通|[缴繳][费費]|水[电電]|[话話][费費]"),
            ("hk-shopping", r"超市|商[场場超]|百[货貨]|便利店|[购購]物|万[宁寧]|萬寧|友和|百老[汇匯]|SOGO|[丰豐][泽澤]|惠康"),
            ("hk-payments", r"信用卡|[电電]子[钱錢]包|AlipayHK|PayMe|BoC Pay|Apple\s*Pay|拍卡"),
        ):
            if re.search(pattern, hk_text, re.I):
                return "hong-kong", subcategory

    if (cross_border and not hk_local and not re.search(r"留[学學]|[学學][费費]|租房|[汇匯]款", text)
            and re.search(r"信用卡|借[记記]卡|刷卡|[签簽][账賬帳]|[银銀][联聯]|八[达達]通|[扫掃]码|Pay|ATM|取[现現]", text, re.I)):
        return "travel", "travel-payments"
    return None


class PublishedTravelOffers(HTMLParser):
    """Read the existing editorial travel cards and their public detail links."""

    def __init__(self):
        super().__init__()
        self.items = []
        self.card = None
        self.field = None

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        if self.card is None:
            if tag == "li" and data.get("data-valid-from") and data.get("data-valid-to"):
                self.card = {"attributes": data, "heading": [], "paragraphs": [], "sources": []}
            return
        if tag == "h3":
            self.field = self.card["heading"]
        elif tag == "p":
            self.field = []
            self.card["paragraphs"].append(self.field)
        elif tag == "a" and safe_source(data.get("href", "")):
            self.card["sources"].append(data["href"])

    def handle_data(self, text):
        if self.field is not None:
            self.field.append(text)

    def handle_endtag(self, tag):
        if tag in ("h3", "p"):
            self.field = None
        if tag != "li" or self.card is None:
            return

        card, self.card = self.card, None
        data = card["attributes"]
        title = "".join(card["heading"]).strip()
        paragraphs = ["".join(value).strip() for value in card["paragraphs"]]
        web_id = data.get("id", "")
        detail_id = data.get("data-detail-id", "")
        if not re.fullmatch(r"[a-z0-9-]+", web_id) or len(paragraphs) < 2:
            return
        is_shared = bool(re.fullmatch(r"[1-9][0-9]*", detail_id))
        if not is_shared and data.get("data-distribution-scope") != "web_only":
            return
        self.items.append({
            "id": detail_id if is_shared else f"web-overseas-{web_id}",
            "webId": None if is_shared else web_id,
            "url": f"/activities/{detail_id}.html" if is_shared else f"/activities/topics/travel-card-offers.html#{web_id}",
            "title": title,
            "institution": data.get("data-merchant") or title.split("·", 1)[0].strip(),
            "region": data.get("data-market") or paragraphs[0],
            "summary": paragraphs[1],
            "validFrom": data["data-valid-from"],
            "validTo": data["data-valid-to"],
            "channel": data.get("data-channel") or "官网 / App",
            "createdAt": data.get("data-added-at"),
            "distributionScope": data.get("data-distribution-scope"),
            "sources": card["sources"],
            "rules": paragraphs[2:-1],
        })


def overseas_groups(activities, as_of):
    classified = {}
    for item in activities:
        category = classify_overseas_activity(item, as_of)
        if category:
            classified.setdefault(category, []).append(item)
    return classified


def write_overseas_pages(activities, as_of):
    published = PublishedTravelOffers()
    published.feed((TOPICS_OUTPUT / "travel-card-offers.html").read_text(encoding="utf-8"))
    by_id = {item["id"]: item for item in activities}
    for item in published.items:
        by_id.setdefault(item["id"], item)
    selected = list(by_id.values())
    groups = overseas_groups(selected, as_of)
    catalog = {
        "categories": {item["id"]: group for (group, _), items in groups.items() for item in items},
        "websiteOffers": [item for items in groups.values() for item in items if item.get("webId")],
    }
    topic_html = overseas_hub_page(selected, as_of)
    (OUTPUT / "overseas-catalog.json").write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (TOPICS_OUTPUT / "overseas-deals.html").write_text(topic_html, encoding="utf-8")


def overseas_hub_page(activities, as_of):
    url = f'{TOPICS_URL}{OVERSEAS_TOPIC["slug"]}.html'
    today = as_of.isoformat()
    classified = overseas_groups(activities, as_of)

    sections = (
        ("hong-kong", "香港本地優惠",
         "搵香港餐飲、超市、商場、八達通同信用卡回贈。參加前先睇發卡地區、指定商戶，以及是否要先登記或綁定電子錢包。",
         "zh-Hant-HK",
         (("查香港及澳門線下刷卡優惠", "travel-card-offers.html#hong-kong-daily"),
          ("查港卡及境外消費回贈", "hk-overseas.html"))),
        ("macau", "澳門本地優惠",
         "查澳門餐飲、購物、酒店、景點和刷卡優惠。付款前核對指定商戶、可用卡種、交易幣種及回贈上限。",
         "zh-Hant-MO",
         (("查港澳線下刷卡優惠", "travel-card-offers.html#hong-kong-daily"),)),
        ("shopping", "海淘购物",
         "查跨境网购和外币线上消费优惠。比较到手价时，把运费、税费、汇率及外币交易费一起计入，再确认发卡地区、指定商户与返现封顶。",
         "zh-CN",
         (("搜索海淘优惠", "/#q=海淘"), ("浏览境外刷卡与返现", "hk-overseas.html"))),
        ("travel", "出境旅行",
         "查机票、酒店、景点门票、租车和出行优惠。预订前区分下单与入住或出发日期，核对适用目的地、付款卡种、税费及退改条件。",
         "zh-CN",
         (("查 Agoda、Klook 等订房优惠", "travel-card-offers.html#hotels"),
          ("查 Trip.com 机票与酒店优惠", "travel-card-offers.html#travel"))),
    )

    section_links = "\n".join(
        f'        <a href="#{slug}" lang="{lang}">{title}</a>'
        for slug, title, _, lang, _ in sections
    )
    section_html = []
    featured_links = {}
    for slug, title, description, lang, links in sections:
        subcategory_links = []
        subcategory_html = []
        for subcategory, label in OVERSEAS_SUBCATEGORIES[slug]:
            items = classified.get((slug, subcategory))
            if not items:
                continue
            # Keep the existing recency order within each group, after straightforward offers.
            featured = sorted(items, key=lambda item: bool(re.search(
                r"受邀|邀[约約]|新客|首[绑綁刷]|抽[奖獎]|随[机機]|隨機|付[费費]会员", item["title"],
            )))[:6]
            subcategory_links.append(f'<a class="seo-topic-pill" href="#{subcategory}">{label}</a>')
            cards = []
            for item in featured:
                region = f'{item["institution"]} · {item["region"]}'
                path = item.get("url", f'/activities/{item["id"]}.html').removeprefix(SITE)
                featured_links.setdefault(f"{SITE}{path}", item["title"])
                cards.append(f"""          <li class="detail-section topic-activity-card">
            <a class="topic-activity-link" href="{escape(path)}">
              <span class="topic-card-title">{escape(item["title"])}</span>
              <span class="topic-card-summary">{escape(item["summary"])}</span>
              <span class="seo-card-meta">{escape(region)} · 截至 {time_element(item["validTo"])}</span>
              <span class="topic-card-action">查看完整规则</span>
            </a>
          </li>""")
            subcategory_html.append(f"""        <section class="topic-category-section" id="{subcategory}" aria-labelledby="{subcategory}-title">
          <h3 id="{subcategory}-title" lang="{lang}">{label}</h3>
          <ul class="activity-directory">
{chr(10).join(cards)}
          </ul>
        </section>""")
        highlights = "\n".join(subcategory_html) or '<p>目前暂无符合收录条件的在期活动，可通过下方入口继续查找。</p>'
        subnav = (f'<nav class="seo-topic-pills" aria-label="{title}二级分类" lang="{lang}">'
                  + "\n".join(subcategory_links) + "</nav>") if subcategory_links else ""
        related = " · ".join(
            f'<a href="{escape(href if href.startswith("/") else "/activities/topics/" + href)}" lang="{lang}">{text}</a>'
            for text, href in links
        )
        section_html.append(f"""      <section class="topic-category-section" id="{slug}" aria-labelledby="{slug}-title">
        <h2 id="{slug}-title" lang="{lang}">{title}</h2>
        <p lang="{lang}">{description}</p>
        {subnav}
        {highlights}
        <p class="seo-card-meta">{related}</p>
      </section>""")

    body = f"""  <main class="info-shell">
    <article class="info-card">
      <nav class="seo-breadcrumb" aria-label="面包屑导航">
        <a href="/">首页</a> / <a href="/activities/topics/">优惠专题</a> / <span aria-current="page">海外活动</span>
      </nav>
      <h1>{OVERSEAS_TOPIC["h1"]}</h1>
      <p>{OVERSEAS_TOPIC["desc"]} <a href="/#category=overseas-deals">打开海外活动列表</a></p>
      <p class="seo-card-meta">本页精选按 {time_element(today)} 的有效期筛选。优惠名额与实际资格请以商户或发卡机构规则为准。</p>
      <nav class="topic-category-nav" aria-label="海外活动分类">
{section_links}
      </nav>
      {TP_OVERSEAS_STRIP_HTML}
      <details id="selection-rules">
        <summary>哪些优惠会收录？</summary>
        <p>收录有官方来源、参与资格、实际优惠和有效期明确的香港、澳门、跨境网购及出境旅行优惠。按实际使用场景归类，发卡地区和账户资格请查看活动详情。常驻列表只展示有效期内的活动。</p>
      </details>
{chr(10).join(section_html)}
      <section class="topic-category-section" id="seasonal" aria-labelledby="seasonal-title">
        <h2 id="seasonal-title">季节专题</h2>
      </section>
    </article>
  </main>"""
    breadcrumb = {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "首页", "item": f"{SITE}/"},
            {"@type": "ListItem", "position": 2, "name": "优惠专题", "item": TOPICS_URL},
            {"@type": "ListItem", "position": 3, "name": "海外活动", "item": url},
        ],
    }
    items = {
        "@type": "ItemList",
        "name": "海外活动专题精选",
        "itemListElement": [
            {"@type": "ListItem", "position": position, "url": link, "name": title}
            for position, (link, title) in enumerate(featured_links.items(), start=1)
        ],
    }
    overseas_meta_desc = (
        f"2026海外及港澳刷卡消费优惠专题（更新于{today}）：分类整理香港餐饮超市八达通、澳门酒店购物、跨境海淘电商与出境机票订房信用卡返现活动，核对发卡地区、报名条件与截止日期。"
    )
    overseas_kw = "海外活动,港卡优惠,香港信用卡回赠,澳门刷卡优惠,海淘信用卡返现,出境游刷卡优惠,八达通优惠,Agoda优惠,Trip.com信用卡优惠,羊毛助手"
    return document(f'2026{OVERSEAS_TOPIC["h1"]}优惠汇总{TITLE_SUFFIX}', overseas_meta_desc, url,
                    "CollectionPage", body, lastmod=today, keywords=overseas_kw, extra_graph=[breadcrumb, items])


def build_topic_page(spec, active_entries, generated_on):
    matched_active = [e for e in active_entries if spec["match"](e)]
    url = f'{TOPICS_URL}{spec["slug"]}.html'
    lastmod = matched_active[0]["lastmod"] if matched_active else generated_on.isoformat()
    page_title = f'{spec["title"]}{TITLE_SUFFIX}'

    top_samples = "；".join(
        f'{e["seo"]["search_title"]}（{e["seo"]["discount_phrase"]}，截止{e["validTo"]}）'
        for e in matched_active[:4]
    ) or "详见下方实时更新列表"
    seo_topic_desc = truncate_clean(
        f'【{generated_on.isoformat()}更新·共{len(matched_active)}条有效】{spec["desc"]} 羊毛助手·羊毛线报活动站核验整理每项活动的优惠额度、适用卡种、截止日期与详细领取步骤。',
        150,
    )

    faq_pairs = [
        (
            f'2026年最新{spec["short"]}活动有哪些？一共有多少条？',
            f'截至 {generated_on.isoformat()}，羊毛助手·羊毛线报活动站共核验收录 {len(matched_active)} 条当前有效的「{spec["short"]}」公开优惠活动。代表性活动包括：{top_samples}。',
        ),
        (
            f'{spec["short"]}怎么领取最划算？需要注意什么？',
            f'建议优先查看各活动详情页中的「快速参与路径」与「名额刷新时间」（如每日0点、8点半或10点放券），绑定对应银行信用卡或借记卡后在指定App或支付收银台核销。',
        ),
    ]
    faq_schema = {
        "@type": "FAQPage",
        "@id": f"{url}#faq",
        "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
            for q, a in faq_pairs
        ],
    }
    breadcrumb_schema = {
        "@type": "BreadcrumbList",
        "@id": f"{url}#breadcrumb",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "首页", "item": f"{SITE}/"},
            {"@type": "ListItem", "position": 2, "name": "银行与渠道优惠专题", "item": TOPICS_URL},
            {"@type": "ListItem", "position": 3, "name": spec["h1"], "item": url},
        ],
    }
    item_list_schema = {
        "@type": "ItemList",
        "@id": f"{url}#itemlist",
        "name": f'{spec["h1"]}精选列表',
        "numberOfItems": len(matched_active),
        "itemListElement": [
            {
                "@type": "ListItem",
                "position": idx,
                "url": f'{DIRECTORY}{e["id"]}.html',
                "name": e["seo"]["search_title"],
            }
            for idx, e in enumerate(matched_active[:30], start=1)
        ],
    }

    bank_counts = {}
    credit_cnt = 0
    for e in matched_active:
        b = e["seo"]["bank_short"]
        bank_counts[b] = bank_counts.get(b, 0) + 1
        if e["isCredit"]:
            credit_cnt += 1
    top_banks_txt = "、".join(
        f"{b}（{cnt}项）"
        for b, cnt in sorted(bank_counts.items(), key=lambda kv: kv[1], reverse=True)[:6]
    ) or "多家主流发卡机构"
    debit_cnt = max(0, len(matched_active) - credit_cnt)

    table_rows = "\n".join(
        f"""            <tr>
              <td><a href="/activities/{e["id"]}.html">{escape(e["seo"]["search_title"])}</a></td>
              <td>{escape(e["bankName"])}</td>
              <td><strong>{escape(e["seo"]["discount_phrase"])}</strong></td>
              <td>{escape(e["region"] or "全国")}</td>
              <td>{e["validTo"]}</td>
            </tr>"""
        for e in matched_active[:10]
    )
    comparison_table_html = ""
    if table_rows:
        comparison_table_html = f"""      <h2>近期重点{escape(spec["short"])}速查表（前 {min(10, len(matched_active))} 项）</h2>
      <div style="overflow-x:auto;margin:0.75rem 0 1.25rem;">
        <table style="width:100%;border-collapse:collapse;font-size:0.9rem;">
          <thead>
            <tr style="background:#f8fafc;text-align:left;border-bottom:2px solid #cbd5e1;">
              <th style="padding:8px 10px;">活动名称与规则入口</th>
              <th style="padding:8px 10px;">发卡/主办机构</th>
              <th style="padding:8px 10px;">核心优惠</th>
              <th style="padding:8px 10px;">适用地区</th>
              <th style="padding:8px 10px;">截止日期</th>
            </tr>
          </thead>
          <tbody>
{table_rows}
          </tbody>
        </table>
      </div>"""

    cards = "\n".join(f"""        <li class="detail-section topic-activity-card">
          <a class="topic-activity-link" href="/activities/{e["id"]}.html" target="_blank" rel="noopener">
            <span class="topic-card-title">{escape(e["seo"]["search_title"])}</span>
            <span class="topic-card-summary"><strong>{escape(e["seo"]["discount_phrase"])}</strong> · {escape(e["desc"])}</span>
            <span class="seo-card-meta">{escape(e["bankName"])} · {escape(e["region"] or "全国")} · {escape(e["channel"] or e["consumeChannel"] or "官方渠道")} · {period(e)}</span>
            <span class="topic-card-action">查看活动详情 <span aria-hidden="true">↗</span></span>
          </a>
        </li>""" for e in matched_active)

    faq_html = "\n".join(
        f"""        <div class="seo-faq-item">
          <h3>{escape(q)}</h3>
          <p>{escape(a)}</p>
        </div>"""
        for q, a in faq_pairs
    )

    body = f"""  <main class="info-shell">
    <section class="info-card">
      <nav class="seo-breadcrumb" aria-label="面包屑导航">
        <a href="/">首页</a> <span aria-hidden="true">/</span>
        <a href="/activities/topics/">优惠专题汇总</a> <span aria-hidden="true">/</span>
        <span>{escape(spec["short"])}</span>
      </nav>
      <h1>{escape(spec["h1"])}</h1>
      <p>{escape(spec["desc"])}</p>
      <div class="seo-ai-summary">
        <p><strong>专题数据速览（更新于 {generated_on.isoformat()}）：</strong>当前共有 <strong>{len(matched_active)}</strong> 项正在进行的{escape(spec["short"])}活动（信用卡专属约 {credit_cnt} 项，借记卡及通用约 {debit_cnt} 项；主要覆盖机构：{escape(top_banks_txt)}）。点击任一活动卡片即可查看完整领取入口、名额限制与核销规则；也可<a href="/">返回首页使用多维实时筛选器</a>。</p>
      </div>
      {TP_OVERSEAS_STRIP_HTML if spec["slug"] in ("hk-overseas", "travel-fuel") else (JTK_DOMESTIC_STRIP_HTML if spec["slug"] in ("jd-douyin-meituan", "wechat-pay", "alipay", "unionpay", "credit-card") else "")}
      <h2>全部优惠专题快速切换</h2>
      {topic_hub_nav_markup(spec["slug"])}
{comparison_table_html}
      <h2>当前有效的{escape(spec["short"])}完整列表（共 {len(matched_active)} 项）</h2>
      <ul class="activity-directory">
{cards}
      </ul>
      <section class="seo-topic-faq">
        <h2>关于{escape(spec["short"])}的常见问答</h2>
{faq_html}
      </section>
    </section>
  </main>"""

    return document(
        page_title,
        seo_topic_desc,
        url,
        "CollectionPage",
        body,
        lastmod=lastmod,
        indexable=True,
        keywords=spec["keywords"],
        extra_graph=[breadcrumb_schema, item_list_schema, faq_schema],
    ), len(matched_active), lastmod


def topics_index_page(topic_stats, active_total, generated_on):
    page_title = f"2026银行优惠专题导航：按银行与支付方式查立减金、返现与红包{TITLE_SUFFIX}"
    summary = (
        f"羊毛助手·羊毛线报活动站优惠专题总导航（更新于{generated_on.isoformat()}），按微信立减金、云闪付、支付宝、信用卡返现、港卡海外回赠、出行酒店订房、支付限额查询及农行、工行、建行、中行等专题汇总 {active_total} 条实时有效活动。"
    )
    keywords = "银行优惠专题,微信立减金汇总,云闪付满减汇总,支付宝银行卡优惠,信用卡返现大全,农行优惠,工行优惠,建行优惠,中行优惠,港卡返现,羊毛助手·羊毛线报活动站"

    def topic_card(href, title, desc):
        return f"""        <li class="detail-section topic-index-card">
          <a class="topic-card-link" href="{href}" target="_blank" rel="noopener">
            <span class="topic-card-title">{title}</span>
            <span class="topic-card-summary">{escape(truncate_clean(desc, 82))}</span>
            <span class="topic-card-action">打开专题 <span aria-hidden="true">↗</span></span>
          </a>
        </li>"""

    grouped_cards = {"payment": [], "card": [], "platform": [], "bank": []}
    guide_topics = ({"slug": slug, "h1": guide["title"], "desc": guide["summary"],
                     "group": "card" if guide.get("lang") == "zh-HK" else "payment"}
                    for slug, guide in GUIDES.items())
    for manual_topic in (OVERSEAS_TOPIC, *MANUAL_TOPICS, *guide_topics):
        grouped_cards[manual_topic["group"]].append(topic_card(
            f'/activities/topics/{manual_topic["slug"]}.html',
            manual_topic["h1"],
            manual_topic["desc"],
        ))
    payment_slugs = {"wechat-pay", "unionpay", "alipay", "red-packet"}
    card_slugs = {"credit-card", "hk-overseas"}
    platform_slugs = {"jd-douyin-meituan", "travel-fuel"}
    for spec, count, _ in topic_stats:
        card_html = topic_card(
            f'/activities/topics/{spec["slug"]}.html',
            f'{escape(spec["short"])}（{count} 条有效）',
            spec["desc"],
        )
        if spec["slug"] in payment_slugs:
            grouped_cards["payment"].append(card_html)
        elif spec["slug"] in card_slugs:
            grouped_cards["card"].append(card_html)
        elif spec["slug"] in platform_slugs:
            grouped_cards["platform"].append(card_html)
        else:
            grouped_cards["bank"].append(card_html)

    body = f"""  <main class="info-shell">
    <section class="info-card">
      <nav class="seo-breadcrumb" aria-label="面包屑导航">
        <a href="/">首页</a> <span aria-hidden="true">/</span>
        <a href="/activities/">活动目录</a> <span aria-hidden="true">/</span>
        <span>银行与渠道优惠专题</span>
      </nav>
      <h1>2026银行优惠与支付立减专题导航</h1>
      <p>{escape(summary)}</p>
      <p>数据更新日期：{generated_on.isoformat()} · <a href="/">返回首页实时筛选全部活动</a> · <a href="/activities/">查看完整活动目录</a></p>
      <nav class="topic-category-nav" aria-label="优惠专题分类">
        <a href="#payment-topics">支付立减与红包</a>
        <a href="#card-topics">信用卡与境外</a>
        <a href="#platform-topics">电商平台与出行</a>
        <a href="#bank-topics">发卡银行</a>
      </nav>
      <section class="topic-category-section" id="payment-topics">
      <h2>支付立减、消费券与红包</h2>
      <ul class="activity-directory">
{chr(10).join(grouped_cards["payment"])}
      </ul>
      </section>
      <section class="topic-category-section" id="card-topics">
      <h2>信用卡、境外返现与旅行订房</h2>
      <ul class="activity-directory">
{chr(10).join(grouped_cards["card"])}
      </ul>
      </section>
      <section class="topic-category-section" id="platform-topics">
      <h2>电商平台、加油充电与交通出行</h2>
      <ul class="activity-directory">
{chr(10).join(grouped_cards["platform"])}
      </ul>
      </section>
      <section class="topic-category-section" id="bank-topics">
      <h2>按热门发卡银行浏览</h2>
      <ul class="activity-directory">
{chr(10).join(grouped_cards["bank"])}
      </ul>
      </section>
    </section>
  </main>"""
    return document(page_title, summary, TOPICS_URL, "CollectionPage", body, lastmod=generated_on.isoformat(), keywords=keywords)


DIRECTORY_SIZE = 100


def directory(entries, generated_on, number=1):
    count = max(1, (len(entries) + DIRECTORY_SIZE - 1) // DIRECTORY_SIZE)
    def href(n):
        return "/activities/" if n == 1 else f"/activities/page-{n}.html"

    first = (number - 1) * DIRECTORY_SIZE
    batch = entries[first:first + DIRECTORY_SIZE]
    heading = f"{generated_on.year}年{generated_on.month}月银行优惠活动目录"
    if number > 1:
        heading += f" · 第{number}页"
    page_title = heading + "｜羊毛助手"
    summary = f"共 {len(entries)} 项有效优惠，本页展示第 {first + 1 if batch else 0} 至 {first + len(batch)} 项。查看银行、消费地区、支付方式、活动期限和领取条件。"
    cards = "\n".join(directory_card(entry) for entry in batch)
    links = " · ".join(
        f'<strong aria-current="page">{n}</strong>' if n == number else
        f'<a href="{href(n)}" aria-label="第{n}页">{n}</a>'
        for n in range(1, count + 1))
    nav = f'<nav aria-label="活动目录分页" style="line-height:2.5">第 {number}/{count} 页　{links}</nav>'
    archive = '<p><a href="/activities/archive.html" rel="nofollow">查看历史活动归档</a></p>' if number == 1 else ""
    body = f"""  <main class="info-shell">
    <section class="info-card">
      <h1>{heading}</h1>
      <p>{escape(summary)}</p>
      <p>共 {len(entries)} 项有效活动（更新于 {generated_on.isoformat()}）。活动名额、参与资格与有效期以所属机构官方公告为准。</p>
      <h2>按银行与支付方式专题快速查找</h2>
      {topic_hub_nav_markup()}
      <p><a href="/">返回首页使用多维筛选器</a> · <a href="/activities/topics/">查看全部{len(TOPIC_SPECS)}个专题汇总页</a></p>
      {nav}
      <ul class="activity-directory">
{cards}
      </ul>
      {nav}
      {archive}
    </section>
  </main>"""
    return document(page_title, summary, SITE + href(number), "CollectionPage", body, lastmod=generated_on.isoformat())


def directory_card(entry):
    return f"""        <li class="detail-section">
          <h2><a href="/activities/{entry["id"]}.html">{escape(entry["seo"]["search_title"])}</a></h2>
          <p><strong>{escape(entry["seo"]["discount_phrase"])}</strong> · {escape(entry["desc"])}</p>
          <p class="seo-card-meta">{escape(entry["bankName"])} · {escape(entry["region"] or "全国")} · {period(entry)}</p>
        </li>"""


def archive_directory(entries, generated_on):
    page_title = f"已结束银行优惠活动规则与历史资料归档（共{len(entries)}项）{TITLE_SUFFIX}"
    summary = (
        f"归档查询羊毛助手·羊毛线报活动站收录的 {len(entries)} 项已结束银行微信立减金、信用卡返现、云闪付消费券、港卡回赠与支付满减历史活动资料，保留原活动有效期、参与门槛与规则记录供核对参考。"
    )
    keywords = "历史银行活动归档,已结束银行优惠查询,往期信用卡活动规则,羊毛助手·羊毛线报活动站"
    cards = "\n".join(f"""        <li class="detail-section">
          <p><strong>已结束</strong></p>
          <h2><a href="/activities/{entry["id"]}.html">{escape(entry["seo"]["search_title"])}</a></h2>
          <p>{escape(entry["desc"])}</p>
          <p class="seo-card-meta">{escape(entry["bankName"])} · {period(entry)}</p>
        </li>""" for entry in entries)
    body = f"""  <main class="info-shell">
    <section class="info-card">
      <h1>已结束银行优惠活动历史资料归档</h1>
      <p>{escape(summary)}</p>
      <p><strong>以下 {len(entries)} 项活动均已结束，不代表当前仍可参与。</strong> 如需领取最新优惠，请前往<a href="/activities/">当前有效活动目录</a>或<a href="/activities/topics/">各银行优惠专题页</a>。</p>
      <ul class="activity-directory">
{cards}
      </ul>
    </section>
  </main>"""
    return document(page_title, summary, f"{DIRECTORY}archive.html", "CollectionPage", body, lastmod=generated_on.isoformat(), indexable=False, keywords=keywords)


def ai_feed(entries, generated_on):
    return {
        "site": BRAND_MAIN,
        "alternateName": SITE_NAME,
        "url": f"{SITE}/",
        "topicsUrl": TOPICS_URL,
        "generatedAt": generated_on.isoformat(),
        "total": len(entries),
        "activities": [{
            "id": entry["id"],
            "title": entry["title"],
            "searchTitle": entry["seo"]["search_title"],
            "searchKeywords": entry["seo"]["keywords"].split(","),
            "summary": entry["desc"],
            "discount": entry["seo"]["discount_phrase"],
            "institution": entry["bankName"],
            "region": entry["region"] or "全国",
            "channel": entry["channel"] or entry["consumeChannel"],
            "cardType": entry["seo"]["card_label"],
            "validFrom": entry["validFrom"],
            "validTo": entry["validTo"],
            "datePublished": entry["datePublished"],
            "dateModified": entry["lastmod"],
            "status": entry["status"],
            "offer": entry["awardDesc"],
            "participation": entry["pathDesc"],
            "url": f'{DIRECTORY}{entry["id"]}.html',
            "sources": list(entry["sources"]),
            **({"relatedCoupons": list(entry["relatedCoupons"])} if entry.get("relatedCoupons") else {}),
        } for entry in entries],
    }


def rss_xml(entries, generated_on):
    items = []
    for entry in entries[:200]:
        link = f'{DIRECTORY}{entry["id"]}.html'
        desc = f'【{entry["bankName"]} · {entry["seo"]["discount_phrase"]}】{clean_line(entry["desc"])} 有效期：{entry["validFrom"]}至{entry["validTo"]}；参与方式：{clean_line(entry["pathDesc"])}'
        items.append(
            "    <item>\n"
            f'      <title>{escape(entry["seo"]["search_title"])}</title>\n'
            f"      <link>{link}</link>\n"
            f'      <guid isPermaLink="true">{link}</guid>\n'
            f"      <description>{escape(desc)}</description>\n"
            f'      <category>{escape(entry["bankName"])}</category>\n'
            f'      <pubDate>{entry["lastmod"]}T00:00:00+08:00</pubDate>\n'
            "    </item>"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
        "  <channel>\n"
        f"    <title>{escape(BRAND_MAIN)} - 最新银行优惠与信用卡返现订阅</title>\n"
        f"    <link>{SITE}/</link>\n"
        f'    <atom:link href="{SITE}/rss.xml" rel="self" type="application/rss+xml" />\n'
        f"    <description>每日核验更新全国及港澳海外银行微信立减金、云闪付满减、支付宝红包、信用卡返现与出行酒店折扣活动（更新于 {generated_on.isoformat()}）。</description>\n"
        "    <language>zh-cn</language>\n"
        f"    <lastBuildDate>{generated_on.isoformat()}T00:00:00+08:00</lastBuildDate>\n"
        + "\n".join(items)
        + "\n  </channel>\n</rss>\n"
    )


def web_list_feed(entries, generated_on):
    data = []
    optional_fields = (
        "consumeChannel", "cardOrg", "cashbackRate", "cashbackText",
        "recurringType", "recurringText",
    )
    for entry in entries:
        item = {
            "id": entry["id"],
            "title": entry["title"],
            "desc": entry["desc"],
            "bankName": entry["bankName"],
            "region": entry["region"] or "全国",
            "channel": entry["channel"],
            "validFrom": entry["validFrom"],
            "validTo": entry["validTo"],
            "createdAt": entry["createdAtRaw"],
            "updatedAt": entry["updatedAtRaw"],
        }
        for field in optional_fields:
            if entry.get(field):
                item[field] = entry[field]
        if entry.get("isCredit"):
            item["isCredit"] = 1
        if entry.get("rawTags"):
            item["tags"] = entry["rawTags"]
        if entry.get("relatedCoupons"):
            item["relatedCoupons"] = list(entry["relatedCoupons"])
        data.append(item)
    return {
        "code": 0,
        "generatedAt": generated_on.isoformat(),
        "total": len(entries),
        "data": data,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("feed", type=Path)
    parser.add_argument("--rules-feed", type=Path, help="Public rule records joined only to IDs in the website list.")
    parser.add_argument("--as-of", required=True, type=date.fromisoformat)
    parser.add_argument("--overseas-only", action="store_true", help="Rebuild the overseas topic from the published website feed and travel cards.")
    args = parser.parse_args()

    feed = json.loads(args.feed.read_text(encoding="utf-8"))
    if args.overseas_only:
        write_overseas_pages(feed["activities"], args.as_of)
        return
    if args.rules_feed:
        rules_feed = json.loads(args.rules_feed.read_text(encoding="utf-8"))
        if rules_feed.get("code") not in (0, 200) or not rules_feed.get("data"):
            raise ValueError("The public rules feed is unavailable.")
        rule_fields = ("awardDesc", "pathDesc", "pathUrl", "cardOrg", "minAmount",
                       "discountAmount", "discountMin", "discountMax", "updatedAtRaw")
        rules_by_id = {str(row["id"]): row for row in rules_feed["data"]}
        for row in feed["data"]:
            rule = rules_by_id.get(str(row["id"]), {})
            row.update({key: rule[key] for key in rule_fields if rule.get(key)})
    elif not any(row.get("awardDesc") or row.get("pathDesc") for row in feed.get("data", [])):
        raise ValueError("A summary-only feed needs --rules-feed to preserve public activity rules.")
    selected, rejected = select_activities(feed, args.as_of)
    active = [
        entry for entry in selected.values()
        if entry["status"] in ("current", "upcoming") and not entry.get("duplicate_of")
    ]
    ended = [
        entry for entry in selected.values()
        if entry["status"] == "ended" and not entry.get("duplicate_of")
    ]
    active.sort(key=lambda entry: (entry["sourceLastmod"], _normalized_created_ts(entry), _safe_auto_id(entry["id"]), str(entry["id"])), reverse=True)
    ended.sort(key=lambda entry: (entry["validTo"], _normalized_created_ts(entry), _safe_auto_id(entry["id"]), str(entry["id"])), reverse=True)
    current = [entry for entry in active if entry["status"] == "current"]
    if not active:
        raise ValueError("No current, complete activities found; published files are untouched.")

    manifest_path = OUTPUT / "manifest.json"
    previous = json.loads(manifest_path.read_text(encoding="utf-8"))["activities"] if manifest_path.exists() else []
    for old in previous:
        entry = selected.get(old["id"])
        if entry and old.get("pagePublished"):
            entry["pagePublished"] = old["pagePublished"]
            entry["lastmod"] = max(entry["lastmod"], entry["pagePublished"])
    published = dict(selected)
    groups = related_index(current)
    pages = {
        entry["id"]: detail(entry, groups, page_published=entry.get("pagePublished"))
        for entry in selected.values()
    }
    for old in previous:
        activity_id = old["id"]
        if not re.fullmatch(r"[1-9][0-9]*", activity_id):
            raise ValueError("Invalid ID in the activity manifest.")
        if activity_id in published:
            continue
        page_path = OUTPUT / f"{activity_id}.html"
        if not page_path.exists():
            continue
        html = page_path.read_text(encoding="utf-8")
        title_match = re.search(r"<title>(.*?)</title>", html, re.I | re.S)
        h1_match = re.search(r"<h1\b[^>]*>(.*?)</h1>", html, re.I | re.S)
        title_or_h1 = " ".join(
            match.group(1) for match in (title_match, h1_match) if match
        )
        if RETIRED_VPN_OR_BF_RE.search(title_or_h1) or RETIRED_VPN_OR_BF_RE.search(html):
            page_path.unlink()
            continue
        status = "ended" if date.fromisoformat(old["validTo"]) < args.as_of else "unavailable"
        entry = {**old, "status": status}
        pages[activity_id] = preserve_detail(html, status)
        published[activity_id] = entry

    for page_path in OUTPUT.glob("*.html"):
        if page_path.stem.isdigit() and page_path.stem not in pages:
            page_path.unlink()

    topic_pages = {}
    topic_stats = []
    for spec in TOPIC_SPECS:
        t_html, active_count, t_lastmod = build_topic_page(spec, current, args.as_of)
        topic_pages[spec["slug"]] = t_html
        topic_stats.append((spec, active_count, t_lastmod))
    topics_home_html = topics_index_page(topic_stats, len(current), args.as_of)

    manifest = {"activities": [
        {key: entry[key] for key in ("id", "lastmod", "validTo", "status", "pagePublished") if key in entry}
        for entry in published.values()
    ]}
    directory_html = directory(current, args.as_of)
    archive_html = archive_directory(ended, args.as_of)
    feed = ai_feed(current, args.as_of)
    feed_json = json.dumps(feed, ensure_ascii=False, indent=2) + "\n"
    llms_text = llms_index(current, args.as_of)
    llms_full_text = llms_full(current, args.as_of)
    rss_text = rss_xml(active, args.as_of)

    def write_if_changed(path: Path, text: str):
        if path.suffix == ".html":
            text = re.sub(r"^[ \t]+$", "", text, flags=re.M)
        if path.exists():
            try:
                if path.read_text(encoding="utf-8") == text:
                    return
            except OSError:
                pass
        path.write_text(text, encoding="utf-8")

    OUTPUT.mkdir(exist_ok=True)
    TOPICS_OUTPUT.mkdir(exist_ok=True)
    well_known = OUTPUT.parent / ".well-known"
    well_known.mkdir(exist_ok=True)
    for activity_id, html in pages.items():
        write_if_changed(OUTPUT / f"{activity_id}.html", html)
    for slug, html in topic_pages.items():
        write_if_changed(TOPICS_OUTPUT / f"{slug}.html", html)
    write_overseas_pages(ai_feed(active + ended, args.as_of)["activities"], args.as_of)
    write_if_changed(TOPICS_OUTPUT / "index.html", topics_home_html)

    write_if_changed(OUTPUT / "index.html", directory_html)
    count = (len(current) + DIRECTORY_SIZE - 1) // DIRECTORY_SIZE
    for number in range(2, count + 1):
        write_if_changed(OUTPUT / f"page-{number}.html", directory(current, args.as_of, number))
    for path in OUTPUT.glob("page-*.html"):
        if re.fullmatch(r"page-[0-9]+", path.stem) and int(path.stem[5:]) > count:
            path.unlink()
    write_if_changed(OUTPUT / "archive.html", archive_html)
    write_if_changed(OUTPUT / "feed.json", feed_json)
    write_if_changed(
        OUTPUT / "web-list.json",
        json.dumps(web_list_feed(active, args.as_of), ensure_ascii=False, separators=(",", ":")) + "\n",
    )
    for slug, (title, description) in TITLES.items():
        path = TOPICS_OUTPUT / f"{slug}.html"
        lang = "zh-HK" if slug == "hk-credit-card-rewards" else None
        write_if_changed(path, revise_metadata(path.read_text(), title, description, lang))
    for slug, html in build_guides(document, current, args.as_of):
        write_if_changed(TOPICS_OUTPUT / f"{slug}.html", html)
    prerender_home(OUTPUT.parent / "index.html", current)
    write_llms(OUTPUT.parent, current, args.as_of)
    write_if_changed(OUTPUT.parent / "sitemap.xml", sitemap_xml(OUTPUT.parent, published))
    write_if_changed(OUTPUT.parent / "rss.xml", rss_text)
    write_if_changed(OUTPUT.parent / "llms.txt", llms_text)
    write_if_changed(well_known / "llms.txt", llms_text)
    write_if_changed(OUTPUT.parent / "llms-full.txt", llms_full_text)
    write_if_changed(manifest_path, json.dumps(manifest, indent=2) + "\n")
    print(
        f"Wrote {len(active)} current/upcoming pages, {len(ended)} historical pages, "
        f"{len(topic_pages) + 1} topic hub pages, and {len(published) - len(selected)} preserved pages."
    )
    print(f"Skipped {rejected} feed rows with invalid dates or missing core information.", file=sys.stderr)


if __name__ == "__main__":
    main()
