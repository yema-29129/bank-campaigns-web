"""Topic copy and matching rules for the static SEO guide pages."""
from html import escape
import re

from seo_geo import SITE, topic_link

GUIDES = {
    "boc-chill-card": {
        "lang": "zh-HK",
        "title": "中銀 Chill Card 10%回贈攻略：上限、門檻與海外網購5%",
        "summary": "2026年12月中銀 Chill Card（BOC Chill World / Platinum Mastercard）回贈詳解：指定商戶 10% 與海外/網購 5% 回贈、每月 HK$1,500 實體門檻、HK$150 額外回贈上限及迎新核對。",
        "as_of": "2026-12-15",
        "rows": (
            ("海外及網購", "World 5%，Platinum 4%（已計基本積分的現金等值）"),
            ("指定 Chill 商戶", "World 10%（每月實體零售簽賬滿 HK$1,500），Platinum 8%（滿 HK$1,000）"),
            ("額外回贈上限", "兩類額外回贈合計每賬戶每曆月 HK$150"),
            ("適用及截止", "香港發行的合資格 Chill Mastercard。現行條款至 2026-12-31。"),
        ),
        "sections": (
            ("怎樣核對迎新及回贈？", "到中銀香港 Chill Card 產品頁選擇卡種，分開查看迎新申請期、簽賬期與日常回贈條款。付款前查指定商戶及店舖的收單分類。"),
            ("海外或網購怎樣避開不合資格交易？", "海外實體零售通常要以外幣結算。同一筆交易同時符合兩類額外回贈時按較高一類計。BoC Pay+、AlipayHK 和 WeChat Pay HK 不屬這項簽賬推廣的合資格交易。"),
        ),
        "faq": (
            ("每個月可以拿多少額外回贈？", "每個賬戶每曆月共用 HK$150 上限，涵蓋海外、網購及指定 Chill 商戶的額外回贈。"),
            ("World 和 Platinum 的門檻一樣嗎？", "指定 Chill 商戶的每月實體簽賬門檻分別為 HK$1,500 及 HK$1,000。"),
        ),
        "sources": (("中銀香港產品及申請頁", "https://www.bochk.com/dam/boccreditcard/chillcard/chi/index.html"),
                    ("中銀香港回贈條款", "https://www.bochk.com/dam/boccreditcard/chillcard/chill_tnc_TC.pdf")),
        "parent": "hk-credit-card-rewards",
        "match": r"Chill Card",
    },
    "aeon-card": {
        "lang": "zh-HK",
        "title": "AEON 信用卡積分換領、查詢及回贈攻略（2026）",
        "summary": "2026香港 AEON 信用卡積分換領教學：AEON HK App 查積分到期日、10萬積分換 HK$400「積分錢」簽賬回贈、WAKUWAKU 6% 網購、紫賞生活額外積分上限與每月 2/20 號感謝日 95 折。",
        "as_of": "2026-12-15",
        "rows": (
            ("適用信用卡", "香港 AEON 發行且按個別積分計劃合資格的信用卡"),
            ("積分兌換", "AEON 官方推廣頁列出可於 AEON HK App 以 100,000 積分換 HK$400 消費回贈，兌換時核對最新選項。"),
            ("指定推廣上限", "2026 年紫賞生活指定推廣每人每階段最高 75,000 額外積分，須查卡種、登記、消費分類及每月上限。"),
            ("到期日", "到積分平台的結餘概要查看個別積分到期日。"),
        ),
        "sections": (
            ("怎樣查積分和換領？", "在 AEON HK App 進入積分獎賞，在結餘概要查有效積分及到期日。按積分獎賞集的有效選項確認所需積分，提交前核對可否取消。"),
            ("迎新、退款及額外積分", "申請迎新時核對是否符合新客定義及指定簽賬期。退款或取消交易可導致獎賞積分調整，附屬卡與主卡可按活動規則合併計算。"),
        ),
        "faq": (
            ("積分到期日在哪裏查？", "到積分平台的獎賞積分結餘概要，查看到期日與積分交易紀錄。"),
            ("退款會影響已賺取的積分嗎？", "AEON 可按退款或取消交易調整該筆交易所獲積分。"),
        ),
        "sources": (("AEON 官方積分常見問題", "https://www.aeon.com.hk/tc/useful-info/faqs-aeon-bonus-point.html"),
                    ("AEON 最新推廣及積分兌換", "https://www.aeon.com.hk/tc/privilege/promo-list.html"),
                    ("AEON 紫賞生活條款", "https://www.aeon.com.hk/tc/privilege/promotion_purplepremium.html")),
        "parent": "hk-credit-card-rewards",
        "match": r"AEON",
    },
    "citic-motion": {
        "lang": "zh-HK",
        "title": "信銀國際 Motion 信用卡 6%回贈：食肆網購門檻與$200上限",
        "summary": "2026年12月信銀國際 Motion 信用卡（inMotion / 中信 Motion）攻略：每月合資格簽賬滿 HK$3,800 享食肆及網購 6% 現金回贈、額外回贈 HK$200 上限與排除項。",
        "as_of": "2026-12-15",
        "rows": (
            ("指定港卡", "香港發行的信銀國際 Motion 信用卡"),
            ("合資格食肆及網購", "每曆月合資格零售簽賬滿 HK$3,800，指定簽賬回贈合計 6%。"),
            ("額外回贈上限", "額外部分 5.6%，每月上限 HK$200，另計 0.4% 基本回贈。"),
            ("現行推廣截止", "2026-12-31，參加前查發卡行是否已更新。"),
        ),
        "sections": (
            ("怎樣計算回贈？", "當月達到 HK$3,800 門檻後，若有 HK$2,000 是合資格食肆或網購簽賬，該部分合計回贈為 HK$120。"),
            ("核對迎新及排除交易", "迎新請查申請渠道、近年持卡紀錄與新客定義。以微信、支付寶、PayMe 或轉數快付款，以及網上超市及部分酒店餐飲，須留意相應排除條款。"),
        ),
        "faq": (
            ("每月回贈上限包括基本回贈嗎？", "HK$200 上限適用於額外回贈部分。"),
            ("食肆與網購回贈怎樣達標？", "同一曆月須先累積 HK$3,800 的合資格零售簽賬，再按合資格食肆和網購交易計算。"),
        ),
        "sources": (("信銀國際 Motion 官方權益", "https://www.cncbinternational.com/personal/promotions/motion_credit_card/tc/index.html"),),
        "parent": "hk-credit-card-rewards",
        "match": r"Motion",
    },
    "sg-banks": {
        "title": "新加坡银行优惠与工行新加坡分行",
        "summary": "查新加坡发卡银行的本地活动与出境消费优惠，核对发卡地、结算币种、客户资格及境外交易费。",
        "as_of": "2026-12-01",
        "rows": (
            ("工行新加坡分行", "在当地官网的个人银行栏目核对银行卡及官方活动。"),
            ("适用卡种／地区", "以每项条款列明的新加坡发卡资格、本地交易区域或旅客适用范围为准。"),
            ("截止及状态", "核对下方活动各自的截止日。"),
        ),
        "sections": (
            ("中国工商银行新加坡分行入口", "从新加坡分行官网打开个人银行服务，按签发卡种查看办卡条件及活动条款。用内地发行的卡在新加坡付款时，请核对对应的内地银行出境优惠。"),
            ("订房和刷卡怎样核对？", "先查发卡地区和指定预订链接，再对比折扣后的总价、币种、税费、退款和换汇费用。"),
        ),
        "faq": (
            ("同一家银行的内地卡和新加坡卡能通用优惠吗？", "请核对活动要求的发卡地区、卡组织和卡种。发卡实体可能不同。"),
            ("在哪里查工行新加坡分行个人业务？", "打开中国工商银行新加坡站并选择个人银行栏目。"),
        ),
        "sources": (("中国工商银行新加坡分行", "https://singapore.icbc.com.cn/"),),
        "parent": "travel-card-offers",
        "match": r"新加坡|Singapore|SGD",
    },
    "utility-bills": {
        "title": "生活缴费与电费立减：微信/云闪付/网上国网",
        "summary": "2026年12月最新水电燃气生活缴费立减汇总：涵盖微信支付生活缴费红包、云闪付各省（含吉林不限卡）缴费满减、建行生活缴费券及网上国网电费立减入口。",
        "as_of": "2026-12-15",
        "rows": (
            ("适用地区", "查看活动标明的省市与缴费机构。"),
            ("优惠力度", "下方仅列已收录且在有效期内的优惠，支付前核对实际抵扣。"),
            ("截止及状态", "以活动页的日期和名额提示为准。"),
        ),
        "sections": (
            ("微信支付生活缴费", "在微信服务内打开生活缴费，选地区和缴费机构，进入收银台核对券或指定银行卡立减。"),
            ("云闪付缴费优惠", "在云闪付选择生活缴费，先确认所在省市和发券活动范围。吉林本地活动以活动详情列明的机构和卡种为准。"),
            ("建行生活缴费立减", "在建行生活查看所在城市的活动与缴费入口，核对优惠券是否已经领取、是否指定建行卡。"),
            ("网上国网电费缴费立减", "先在网上国网绑定供电户号，再查看缴费渠道和收银台是否显示优惠。"),
        ),
        "faq": (
            ("生活缴费优惠能跨地区使用吗？", "请按活动规定的缴费省市和机构使用，支付前核对绑定户号的地区。"),
            ("在哪确认电费是否真的立减？", "提交付款前，在指定渠道的收银台检查优惠明细和实付金额。"),
        ),
        "sources": (("国家电网官网", "https://www.sgcc.com.cn/"),),
        "parent": "wechat-pay",
        "match": r"缴费|网上国网|电费|水费|燃气",
    },
    "alipay-rules": {
        "title": "网商银行福利金怎么领取？支付宝百次立减规则与限次",
        "summary": "一步查清网商银行福利金领取入口、领取条件与1万福利金抵1元抵现规则，以及2026支付宝百次立减怎么开通、活动次数获取和每日限用1-2次细则。",
        "as_of": "2026-12-15",
        "rows": (
            ("支付宝多次立减", "在支付宝卡包打开对应活动，核对每次金额、每日限次、可用商户和有效期。"),
            ("网商银行福利金", "从活动页主动领取。抵现按网商银行规则及结算页的可用额度核对。"),
            ("适用与状态", "以账号显示的领取资格、卡包规则及实际支付页面为准。"),
        ),
        "sections": (
            ("支付宝百次立减规则在哪看？", "打开支付宝卡包，再进入该条红包详情。检查展示总额、单次可减金额、可用商家、支付方式和退款规则。本站另收录储蓄卡线下扫码的百次立减活动，请以账号内专属规则和收银台优惠为准。"),
            ("网商银行福利金怎么领取？", "在支付宝打开网商银行，进入福利和我的福利金，查看待领取权益。逾期未领会失效。官方现行公开规则列明 1 万福利金可抵 1 元，实际可抵扣取决于使用场景和页面上限。"),
        ),
        "faq": (
            ("支付宝百次立减怎么开通？活动次数怎么获取？", "从支付宝活动页或合作银行官方 App 指定入口进入，绑定合资格银行卡并确认开通；次数一般来自首次报名、卡种资格或页面列明的任务，成功后以卡包显示为准。"),
            ("支付宝百次立减/百日立减每日使用次数限制是多少？", "不同银行批次不完全相同，常见为每日 1—2 次，并同时受总次数、累计优惠上限、合资格商户与有效期限制；支付前应打开券面规则核对。"),
            ("网商银行福利金怎么领取？领取条件是什么？", "在支付宝进入网商银行小程序或打开网商银行 App，到福利金专区查看当前账户任务；完成合资格任务后须在到期前手动领取，账户、地区与任务条件以页面为准。"),
            ("网商银行福利金可以直接提现吗？怎么抵现？", "不可以直接提现。官方现行规则列明 1 万福利金可抵 1 元，按福利金页面用于指定手续费抵扣或权益兑换，实际用途和单次上限以结算页为准。"),
        ),
        "sources": (("支付宝红包使用规则", "https://render.alipay.com/p/c/180020570000129661/index.html"),
                    ("网商银行福利金规则", "https://render.mybank.cn/p/yuyan/180020590000000069/index.html")),
        "parent": "alipay",
        "match": r"网商银行|百次立减",
    },
}


def build_guides(document, entries, as_of):
    for slug, guide in GUIDES.items():
        url = SITE + topic_link(slug)
        language = guide.get("lang", "zh-CN")
        title = f"{as_of.year}年{as_of.month}月{guide['title']}" if slug == "utility-bills" else guide["title"]
        table = "".join(f'<tr><th scope="row">{escape(label)}</th><td>{escape(value)}</td></tr>' for label, value in guide["rows"])
        rules = "".join(f'<section><h2>{escape(heading)}</h2><div><p>{escape(copy)}</p></div></section>'
                        for heading, copy in guide["sections"])
        faq = "".join(f'<div class="seo-faq-item"><h3>{escape(q)}</h3><p>{escape(a)}</p></div>' for q, a in guide["faq"])
        sources = "".join(f'<li><a href="{escape(link)}">{escape(label)}</a></li>' for label, link in guide["sources"])
        related = [
            e for e in entries if re.search(guide["match"], " ".join(e[key] for key in ("title", "desc", "region", "bankName")), re.I)
        ][:6]
        related_html = "".join(
            f'<li><a href="/activities/{e["id"]}.html">{escape(e["seo"]["search_title"])}</a> · {e["validTo"]}</li>'
            for e in related
        )
        related_section = f'<h2>当前有效活动</h2><ul>{related_html}</ul>' if related else ""
        body = f"""<main class="info-shell"><article class="info-card">
          <nav aria-label="专题导航"><a href="{topic_link(guide['parent'])}">查看相关专题</a> · <a href="/activities/topics/">全部专题</a></nav>
          <h1>{escape(title)}</h1><p>{escape(guide['summary'])}</p>
          <table class="seo-facts"><tbody>{table}</tbody></table>
          {rules}
          <section id="faq"><h2>常见问题</h2>{faq}</section>
          {related_section}
          <h2>官方来源</h2><ul>{sources}</ul>
        </article></main>"""
        schema = {"@type": "FAQPage", "@id": f"{url}#faq", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in guide["faq"]
        ]}
        yield slug, document(f"{title}｜羊毛助手", guide["summary"], url, "WebPage", body,
                             lastmod=guide.get("as_of"), lang=language, extra_graph=[schema])
