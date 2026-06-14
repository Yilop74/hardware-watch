/* =============================================
   装机配件价格看板 - 中英文语言包
   ============================================= */
const LANG = {
  zh: {
    // 页面标题
    "page.title": "装机配件价格看板",

    // 顶部标题栏
    "header.title": "装机配件价格看板",
    "header.lastUpdate": "最后更新:",
    "header.hamburger": "切换侧边栏",

    // 副标题
    "subtitle": "价格基于多平台最低价汇总，周/月/季K展示 OHLC",

    // 侧边栏 — 产品
    "sidebar.products": "📦 监控产品",
    "sidebar.filter": "📡 平台筛选",
    "sidebar.selectAll": "全选",
    "sidebar.deselectAll": "取消全选",

    // 通用加载 / 空状态
    "loading": "加载中...",
    "noProducts": "暂无产品",

    // 图表区
    "chart.selectProduct": "请选择一个产品",
    "chart.legend.toggle": "K线切换",
    "line.empty": "请勾选平台以查看价格走势",
    "candle.empty": "请选择平台查看 K 线",
    "candle.error": "K线加载失败",

    // K线周期
    "ktype.weekly": "周K",
    "ktype.monthly": "月K",
    "ktype.quarterly": "季K",

    // 状态栏
    "status.connecting": "正在连接...",
    "status.running": "运行中",
    "status.waiting": "等待数据",
    "status.failed": "连接失败",
    "status.lastUpdate": "最后更新:",
    "status.products": "产品:",
    "status.platforms": "平台:",
    "status.source": "来源:",
    "status.debug": "🛠️ 调试",

    // Toast 通知
    "toast.platformError": "平台数据加载失败",
    "toast.candleError": "K线数据加载失败",
    "toast.productError": "产品列表加载失败，请检查后端服务",
    "toast.retry": "🔄 重试加载产品",

    // 调试面板
    "debug.title": "⚠️ 调试面板 (错误日志)",

    // 语言切换按钮（显示另一种语言的缩写）
    "lang.switch": "🌐 EN",

    // 时间范围
    "slider.label": "📅 时间范围",
  },

  en: {
    // 页面标题
    "page.title": "PC Parts Price Dashboard",

    // 顶部标题栏
    "header.title": "PC Parts Price Dashboard",
    "header.lastUpdate": "Last update:",
    "header.hamburger": "Toggle sidebar",

    // 副标题
    "subtitle": "Prices aggregated from multi-platform lowest offers. W/M/Q K-lines show OHLC",

    // 侧边栏 — 产品
    "sidebar.products": "📦 Monitored Products",
    "sidebar.filter": "📡 Platform Filter",
    "sidebar.selectAll": "Select All",
    "sidebar.deselectAll": "Deselect All",

    // 通用加载 / 空状态
    "loading": "Loading...",
    "noProducts": "No products",

    // 图表区
    "chart.selectProduct": "Select a product",
    "chart.legend.toggle": "K-line toggle",
    "line.empty": "Check platforms to view price trends",
    "candle.empty": "Select a platform to view K-line",
    "candle.error": "K-line load failed",

    // K线周期
    "ktype.weekly": "Weekly",
    "ktype.monthly": "Monthly",
    "ktype.quarterly": "Quarterly",

    // 状态栏
    "status.connecting": "Connecting...",
    "status.running": "Running",
    "status.waiting": "Waiting for data",
    "status.failed": "Connection failed",
    "status.lastUpdate": "Last update:",
    "status.products": "Products:",
    "status.platforms": "Platforms:",
    "status.source": "Source:",
    "status.debug": "🛠️ Debug",

    // Toast 通知
    "toast.platformError": "Platform data load failed",
    "toast.candleError": "K-line data load failed",
    "toast.productError": "Product list load failed, please check backend",
    "toast.retry": "🔄 Retry loading products",

    // 调试面板
    "debug.title": "⚠️ Debug Panel (Error Log)",

    // 语言切换按钮（显示另一种语言的缩写）
    "lang.switch": "🌐 中",

    // 时间范围
    "slider.label": "📅 Time Range",
  }
};

// 当前语言
let _currentLang = null;

// 获取当前语言
function getLang() {
  if (_currentLang) return _currentLang;
  var saved = localStorage.getItem('pcwork_lang');
  if (saved === 'zh' || saved === 'en') return saved;
  // 检测浏览器语言
  var navLang = (navigator.language || navigator.userLanguage || '').toLowerCase();
  return navLang.indexOf('en') === 0 ? 'en' : 'zh';
}

// 设置语言
function setLang(lang) {
  if (lang !== 'zh' && lang !== 'en') lang = 'zh';
  _currentLang = lang;
  localStorage.setItem('pcwork_lang', lang);
}

// 翻译：获取当前语言下 key 对应的文本。若 key 不存在则返回 key 本身
function t(key) {
  var lang = getLang();
  var langPack = LANG[lang];
  return langPack[key] || key;
}

// 便利函数：设置元素的 textContent 为 key 对应的翻译
function setText(el, key) {
  if (!el) return;
  el.textContent = t(key);
}

// 遍历所有 [data-lang] 元素并替换文本
function applyLang() {
  var lang = getLang();
  _currentLang = lang;
  localStorage.setItem('pcwork_lang', lang);

  // 静态 [data-lang] 元素
  document.querySelectorAll('[data-lang]').forEach(function(el){
    var key = el.getAttribute('data-lang');
    el.textContent = t(key);
  });

  // 语言切换按钮特殊处理：显示另一种语言的缩写
  var toggle = document.getElementById('langToggle');
  if (toggle) {
    toggle.textContent = t('lang.switch');
  }

  // 汉堡菜单 aria-label
  var hamburger = document.getElementById('hamburgerBtn');
  if (hamburger) {
    hamburger.setAttribute('aria-label', t('header.hamburger'));
  }

  // 更新页面标题
  document.title = t('page.title');

  // 通知应用内其他部件语言已变更（用于动态生成的文本）
  var evt = document.createEvent('Event');
  evt.initEvent('langchange', true, true);
  document.dispatchEvent(evt);
}

// 语言切换初始化（在 DOMContentLoaded 或立即执行）
(function() {
  // 如果 lang.js 在 head 中加载，等到 DOM 就绪
  if (document.readyState === 'complete' || document.readyState === 'interactive') {
    applyLang();
  } else {
    document.addEventListener('DOMContentLoaded', applyLang);
  }
})();
