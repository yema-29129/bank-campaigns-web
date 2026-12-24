# 领券中心与活动关联

活动站的 /coupons.html 由 tools/coupon_catalog.py 生成。它先筛当前有效的券，再输出静态精选页、浏览器匹配配置和路由表。配置源为 config/cps-offers.json，其中 active_provider 和 active_url 记录当前采用的来源。commission_comparison 有同券面、同受众、同统计周期的已结算数据时，构建流程优先选每次合格点击净收入更高的一方。

活动页生成器沿用现有活动同步。新活动根据明确券品标识、标题、分类、地区和正文匹配，命中后在活动规则下最多展示 2 个入口。通用活动的候选要等到有本站转化数据才设 generic_fallback。涉及境外账户、地区或目的地的活动按对应渠道展示。配置中尚无已核验的纯境外推广入口。

## 部署检查

1. 先检查 DNS、HTTPS、GitHub Pages 源站和 Cloudflare SSL 模式。bank.vooqqqm.com 的源站 CNAME 为 yema-29129.github.io，由 Cloudflare 代理。Cloudflare Workers Routes 要求该 hostname 已开启代理。
2. 在 Cloudflare 的 vooqqqm.com 区域部署 edge/wrangler.toml 所定义的 Worker，只匹配 bank.vooqqqm.com/go/*。启用代理前记录原 DNS 配置，以便遇到证书或响应异常时恢复。
3. 部署前先在隔离环境检查 Worker，验证已登记 slug 返回 302、Location 指向核验的推广 URL、未知或过期 slug 返回 404，以及查询参数无法改变目的地。上线后逐条验证路由，确认首页、活动详情、robots.txt 和 sitemap.xml 仍可正常访问。
4. 站点部署使用包含 [seo-only] 的提交信息。领券页的每个外链标注 sponsored nofollow noopener。活动源站链接仍按银行原规则展示。
5. 每次新增券只填写平台已核验的优惠、地域与期限，核对非微信浏览器能否正常打开。联盟密钥保存在服务端或 GitHub Actions Secrets。现有周期任务只处理活动匹配、静态渲染及已核验链接，云瞻目录自动采集需要已授权的 API 联调。
6. 运行 node tools/test-cps-coupon-buttons.mjs，构建后再运行 python3 scripts/verify_seo_geo.py --all。在新部署版本中核对 robots.txt 的 /go/ 排除、领券中心 canonical、sitemap 和详情页挂载。

## 有待核验的渠道

- 携程香港酒店、香港海洋公园门票和火车票已使用同名站点生成并回测。国际机票虽完成转链，但公开落地检查返回 HTTP 432，配置暂挂起。
- Trip.com 后台显示账号审核中。Airalo 香港 eSIM 已通过 Travelpayouts 活动站项目以同名 Sub ID 取链并回测。Klook 和 KKday 的香港机场快线落地在测试环境均返回 HTTP 403，先暂停。Travelpayouts 中活动站项目的 Trip.com 联接申请被拒。
- 聚推客与云瞻的显示佣金只是对照资料。未掌握同券面对应的净结算额及转化时，保持已核验配置，待数据齐全再比较。
