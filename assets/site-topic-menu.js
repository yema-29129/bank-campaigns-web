(() => {
  'use strict';

  const openMenuSelector = '.site-topic-menu[open]';
  const WX_ID = 'johnny-yema';
  const WX_QR = '/assets/wechat-contact-qr.jpg';
  const MP_QR = '/assets/miniprogram-qr.jpg';
  const WX_ICON = '<svg class="ym-nav-wx-dot" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M8.6 4C4.95 4 2 6.46 2 9.5c0 1.73.96 3.28 2.47 4.29l-.63 1.9 2.2-1.1c.81.26 1.67.41 2.56.41.28 0 .56-.02.83-.05-.18-.53-.28-1.1-.28-1.68 0-3.17 3.06-5.74 6.85-5.74.19 0 .38.01.57.02C15.96 5.48 12.62 4 8.6 4zm-2.2 3.2a.9.9 0 1 1 0 1.8.9.9 0 0 1 0-1.8zm4.4 0a.9.9 0 1 1 0 1.8.9.9 0 0 1 0-1.8zm5.2 1.55c-3.23 0-5.85 2.16-5.85 4.82 0 2.67 2.62 4.83 5.85 4.83.75 0 1.47-.12 2.13-.34l1.86.93-.53-1.6c1.46-.86 2.39-2.25 2.39-3.82 0-2.66-2.62-4.82-5.85-4.82zm-1.95 2.7a.78.78 0 1 1 0 1.56.78.78 0 0 1 0-1.56zm3.9 0a.78.78 0 1 1 0 1.56.78.78 0 0 1 0-1.56z"/></svg>';

  let mobileHubModal = null;

  async function copyWxId(btn) {
    let ok = false;
    if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
      try {
        await navigator.clipboard.writeText(WX_ID);
        ok = true;
      } catch {
        ok = false;
      }
    }
    if (!ok) {
      try {
        const ta = document.createElement('textarea');
        ta.value = WX_ID;
        ta.setAttribute('readonly', '');
        ta.style.position = 'fixed';
        ta.style.opacity = '0';
        document.body.appendChild(ta);
        ta.select();
        ok = document.execCommand('copy');
        ta.remove();
      } catch {
        ok = false;
      }
    }
    if (btn) {
      const orig = btn.dataset.origText || btn.textContent;
      btn.dataset.origText = orig;
      btn.textContent = ok ? '已复制 ✓' : WX_ID;
      btn.classList.add('is-copied');
      setTimeout(() => {
        btn.textContent = orig;
        btn.classList.remove('is-copied');
      }, 1800);
    }
  }

  function ensureMobileHubModal() {
    if (mobileHubModal || !document.body) return mobileHubModal;
    mobileHubModal = document.createElement('div');
    mobileHubModal.id = 'ymNavDualModal';
    mobileHubModal.className = 'ym-nav-mobile-modal hidden';
    mobileHubModal.setAttribute('aria-hidden', 'true');
    mobileHubModal.innerHTML = `
      <div class="ym-nav-mobile-backdrop" data-ym-nav-close="1"></div>
      <div class="ym-nav-mobile-dialog" role="dialog" aria-modal="true" aria-label="加入微信社群或打开小程序">
        <div class="ym-nav-tabs" role="tablist">
          <button type="button" class="ym-nav-tab is-active" role="tab" aria-selected="true" data-ym-nav-tab="wx">💬 加微信进群</button>
          <button type="button" class="ym-nav-tab" role="tab" aria-selected="false" data-ym-nav-tab="mp">📱 微信小程序</button>
        </div>
        <div class="ym-nav-pane" data-ym-nav-pane="wx">
          <div class="ym-nav-pane-qr">
            <img src="${WX_QR}" alt="HAIMA_Johnny 个人微信二维码" width="760" height="1086" loading="eager" decoding="sync">
          </div>
          <p class="ym-nav-pane-title">免费加入微信社群（微信号 ${WX_ID}）</p>
          <p class="ym-nav-pane-desc">免费加入微信群，及时薅羊毛，每个月最低500元。手机端可长按二维码识别或复制微信号添加。</p>
          <div class="ym-nav-pane-actions">
            <button type="button" class="ym-nav-pane-btn is-primary" data-ym-nav-copy="1">复制微信号</button>
            <button type="button" class="ym-nav-pane-btn" data-ym-nav-close="1">关闭</button>
          </div>
        </div>
        <div class="ym-nav-pane hidden" data-ym-nav-pane="mp">
          <div class="ym-nav-pane-qr">
            <img src="${MP_QR}" alt="羊毛助手Pro微信小程序码" width="320" height="338" loading="eager" decoding="sync">
          </div>
          <p class="ym-nav-pane-title">「羊毛助手Pro」微信小程序</p>
          <p class="ym-nav-pane-desc">微信扫一扫或手机端长按识别，方便一键跳转、及时领取优惠。</p>
          <div class="ym-nav-pane-actions">
            <button type="button" class="ym-nav-pane-btn" data-ym-nav-close="1">关闭</button>
          </div>
        </div>
      </div>
    `;
    document.body.appendChild(mobileHubModal);
    mobileHubModal.querySelectorAll('img').forEach((img) => {
      if (typeof img.decode === 'function') img.decode().catch(() => {});
    });
    return mobileHubModal;
  }

  function switchMobileTab(tabKey) {
    if (!mobileHubModal) return;
    mobileHubModal.querySelectorAll('[data-ym-nav-tab]').forEach((btn) => {
      const active = btn.dataset.ymNavTab === tabKey;
      btn.classList.toggle('is-active', active);
      btn.setAttribute('aria-selected', String(active));
    });
    mobileHubModal.querySelectorAll('[data-ym-nav-pane]').forEach((pane) => {
      pane.classList.toggle('hidden', pane.dataset.ymNavPane !== tabKey);
    });
  }

  function openMobileHubModal(defaultTab = 'wx') {
    const modal = ensureMobileHubModal();
    if (!modal) return;
    switchMobileTab(defaultTab);
    modal.classList.remove('hidden');
    modal.setAttribute('aria-hidden', 'false');
  }

  function closeMobileHubModal() {
    if (!mobileHubModal) return;
    mobileHubModal.classList.add('hidden');
    mobileHubModal.setAttribute('aria-hidden', 'true');
  }

  function upgradeNavQrBlocks() {
    document.querySelectorAll('.site-nav-qr').forEach((box) => {
      if (box.dataset.ymUpgraded === '1') return;
      box.dataset.ymUpgraded = '1';
      const btn = box.querySelector('.site-nav-qr-btn');
      if (btn) {
        btn.innerHTML = `${WX_ICON}<span>加微信群 / 小程序</span>`;
        btn.setAttribute('aria-label', '加个人微信进群或打开微信小程序');
      }
      const pop = box.querySelector('.site-nav-qr-pop');
      if (pop) {
        pop.classList.add('is-dual-hub');
        pop.setAttribute('aria-label', '个人微信社群与微信小程序二维码');
        pop.innerHTML = `
          <div class="ym-nav-dual-grid">
            <div class="ym-nav-hub-col is-wx-primary">
              <span class="ym-nav-hub-badge">群主直拉 · 免费进群</span>
              <p class="ym-nav-hub-title">免费加入微信社群</p>
              <div class="ym-nav-hub-qr is-wx-crop">
                <img src="${WX_QR}" alt="HAIMA_Johnny 个人微信二维码" width="158" height="158" loading="eager" decoding="sync">
              </div>
              <div class="ym-nav-hub-wxid">
                <code>${WX_ID}</code>
                <button type="button" class="ym-nav-copy-btn" data-ym-nav-copy="1">复制微信号</button>
              </div>
              <p class="ym-nav-hub-sub">免费加入微信群，及时薅羊毛，每个月最低500元。</p>
            </div>
            <div class="ym-nav-hub-col is-mp-col">
              <span class="ym-nav-hub-badge">实时同步 · 方便跳转</span>
              <p class="ym-nav-hub-title">「羊毛助手Pro」小程序</p>
              <div class="ym-nav-hub-qr is-mp-fit">
                <img src="${MP_QR}" alt="羊毛助手Pro微信小程序二维码" width="158" height="158" loading="eager" decoding="sync">
              </div>
              <p class="ym-nav-hub-sub">微信扫一扫进入小程序，方便一键跳转、及时领取优惠。</p>
            </div>
          </div>
        `;
      }
    });

    // 手机端首页（.radar-page <= 860px）顶部导航被折叠进汉堡菜单，因此在顶部品牌栏右侧补一个首屏直达「加微信」绿色胶囊按钮
    const radarBrandBar = document.querySelector('.radar-page .site-brand-bar');
    if (radarBrandBar && !radarBrandBar.querySelector('.ym-mobile-top-wx-btn')) {
      const mobileTopBtn = document.createElement('button');
      mobileTopBtn.type = 'button';
      mobileTopBtn.className = 'ym-mobile-top-wx-btn';
      mobileTopBtn.setAttribute('data-ym-mobile-wx-open', '1');
      mobileTopBtn.setAttribute('aria-label', '加个人微信进群或打开小程序');
      mobileTopBtn.innerHTML = `${WX_ICON}<span>加微信群</span>`;
      radarBrandBar.appendChild(mobileTopBtn);
    }

    ensureMobileHubModal();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', upgradeNavQrBlocks, { once: true });
  } else {
    upgradeNavQrBlocks();
  }

  document.addEventListener('click', (event) => {
    document.querySelectorAll(openMenuSelector).forEach((menu) => {
      if (!menu.contains(event.target)) menu.open = false;
    });

    const copyBtn = event.target.closest('[data-ym-nav-copy]');
    if (copyBtn) {
      event.preventDefault();
      event.stopPropagation();
      void copyWxId(copyBtn);
      return;
    }

    const tabBtn = event.target.closest('[data-ym-nav-tab]');
    if (tabBtn) {
      event.preventDefault();
      event.stopPropagation();
      switchMobileTab(tabBtn.dataset.ymNavTab);
      return;
    }

    if (event.target.closest('[data-ym-nav-close]')) {
      event.preventDefault();
      event.stopPropagation();
      closeMobileHubModal();
      return;
    }

    if (event.target.closest('[data-ym-mobile-wx-open]')) {
      event.preventDefault();
      event.stopPropagation();
      openMobileHubModal('wx');
      return;
    }

    const qrBox = event.target.closest('.site-nav-qr');
    const qrBtn = event.target.closest('.site-nav-qr-btn');
    if (qrBox && qrBtn) {
      if (window.matchMedia('(max-width: 860px)').matches) {
        event.preventDefault();
        event.stopPropagation();
        openMobileHubModal('wx');
        return;
      }
    }
  }, true);

  document.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape') return;
    if (mobileHubModal && !mobileHubModal.classList.contains('hidden')) {
      event.preventDefault();
      event.stopPropagation();
      closeMobileHubModal();
      return;
    }
    const menu = document.querySelector(openMenuSelector);
    if (!menu) return;
    menu.open = false;
    menu.querySelector('summary').focus();
    event.stopPropagation();
  }, true);
})();


// Previously published bank activity pages share this deferred script.
if (/^\/activities\/[0-9]+\.html$/.test(location.pathname) && !document.querySelector('script[src^="/assets/monetization.js"]')) {
  const script = document.createElement('script');
  script.src = '/assets/monetization.js?v=20261225-ux2';
  document.head.append(script);
}
