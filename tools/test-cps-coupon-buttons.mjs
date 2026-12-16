import assert from 'node:assert/strict';
import partner from '../assets/jutuike-partner.js';

const officialKeys = [
  'meituan_waimai','meituan_diedie','jd_waimai','jd_waimai_subsidy_draw','eleme_waimai','eleme_friday_redpacket','taobao_shangou','didi_taxi','huaxiaozhu_taxi','meituan_shangou','movie_tickets','meituan_tuangou','kfc_order','jd_drinks','didi_hotel','fliggy_tickets','luckin_coffee','starbucks_order','didi_daijia','tongcheng_internal_hotel','tongcheng_hotel','fliggy_daily_hotel','fliggy_hotel','fliggy_budget_hotel','fliggy_hotel_coupons','fliggy_hotel_flash','fliggy_hotel_points','fliggy_homestay_flash','fliggy_flight','fliggy_gov_subsidy','fliggy_homestay','pdd_flash_sale','pdd_coupon_center','jd_tuangou','tongcheng_hotel_presale','tongcheng_budget_hotel','tongcheng_homestay','scenic_tickets_promotion','hotel_distribution','meituan_shenquan_pack','meituan_bounty_redpacket','meituan_bawangcan','meituan_watsons','meituan_medicine','meituan_drinks_hub','meituan_shenjia','meituan_supermarket','meituan_fruit','meituan_selected_shops','meituan_shichiguan','nayuki_tea','heytea_order','pizzahut_order','burgerking_order','pagoda_fruit','scenic_bj_zoo','scenic_sh_ocean','scenic_gz_tower','scenic_gz_pearl','scenic_sz_folk','scenic_sz_diwang','scenic_cd_happy','scenic_cd_polar','scenic_sy_wuzhizhou','scenic_sy_yalong','scenic_hz_tianmu','scenic_xa_qinling','jd_double_99','jd_seckill','jd_selected','didi_car_inspection','fliggy_rent_car','tongcheng_taxi','didi_bus','didi_flight','jtk_express','jtk_member_recharge'
];
assert.equal(officialKeys.length, 77);
for (const key of officialKeys) {
  const item = partner.CPS_KEY_MAP[key];
  assert.ok(item, `missing official coupon key: ${key}`);
  assert.match(item.url, /^https:\/\//);
  assert.doesNotMatch(item.url, /(?:jfshou\.cn|qipiao\.net)/i);
}

const scenic = {title:'千岛湖景区',awardDesc:'活动规则\n\n【关联领券跳转】\n关联领券：特惠门票(scenic_tickets_promotion)'};
assert.deepEqual(partner.extractExplicitCouponIds(scenic), ['scenic_tickets_promotion']);
assert.deepEqual(partner.matchOffers(scenic).map(x=>x.url), ['https://a.feizhu.com/3Sg31h','https://dpurl.cn/4eDhTsuz']);
let html = partner.renderRuleCouponButtons(scenic.awardDesc, scenic);
assert.match(html, /<a /); assert.match(html, /href="https:\/\/a\.feizhu\.com\/3Sg31h"/); assert.doesNotMatch(html, /scenic_tickets_promotion/);

const amex = {title:'宁波百夫长卡·精选餐厅季减300元',region:'全国',awardDesc:'宁波银行美国运通百夫长白金卡可参加\n\n【关联领券跳转】\n关联领券：美团团购(meituan_tuangou)'};
assert.deepEqual(partner.extractExplicitCouponIds(amex), ['meituan_tuangou']);
assert.deepEqual(partner.matchOffers(amex).map(x=>x.url), ['https://dpurl.cn/4eDhTsuz']);
html = partner.renderRuleCouponButtons(amex.awardDesc, amex);
assert.match(html, /href="https:\/\/dpurl\.cn\/4eDhTsuz"/); assert.doesNotMatch(html, /meituan_tuangou/);
assert.ok(partner.matchOffers({title:'美国运通百夫长卡境内黑珍珠餐厅立减',region:'全国'}).some(x=>x.url==='https://dpurl.cn/4eDhTsuz'));

const multi = '关联领券：特惠门票(scenic_tickets_promotion)、同程内部价(tongcheng_internal_hotel)、美团酒店(hotel_distribution)';
assert.deepEqual(partner.parseCouponTokensFromText(multi), ['scenic_tickets_promotion','tongcheng_internal_hotel','hotel_distribution']);
html = partner.renderRuleCouponButtons(multi, {});
for (const url of ['https://a.feizhu.com/3Sg31h','https://mp.elong.com/tenthousandaura/','https://a.feizhu.com/25j5zj']) assert.ok(html.includes(url));
assert.doesNotMatch(partner.stripCouponBlock(`正文\n\n【关联领券跳转】\n${multi}`), /关联领券|scenic_tickets_promotion/);
assert.deepEqual(partner.extractExplicitCouponIds({ title: '千岛湖景区', relatedCoupons: ['scenic_tickets_promotion'] }), ['scenic_tickets_promotion']);
assert.deepEqual(partner.extractExplicitCouponIds({ title: '宁波百夫长卡', relatedCoupons: 'meituan_tuangou' }), ['meituan_tuangou']);
for (const pddKey of ['pdd_daily_welfare','pdd_smash_egg','pdd_today_deduct','pdd_brand_clearance','pdd_official_subsidy']) {
  assert.match(partner.CPS_KEY_MAP[pddKey].url, /^https:\/\/mobile\.yangkeduo\.com\//);
}
console.log(`CPS coupon button tests passed (${officialKeys.length} official keys, ${Object.keys(partner.CPS_KEY_MAP).length} including aliases).`);
