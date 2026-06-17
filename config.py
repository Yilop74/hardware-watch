"""
配置模块 - 所有可变配置集中于此。
"""
import sys
import os

# Windows 强制 UTF-8 输出
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[union-attr]

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_PATH = os.path.join(BASE_DIR, 'gpu_prices.db')
CRAWLER_LOG = os.path.join(BASE_DIR, 'crawler.log')
APP_LOG = os.path.join(BASE_DIR, 'app.log')
LOCK_FILE = os.path.join(BASE_DIR, 'crawler.lock')

# 爬虫模式: "static" 使用 requests, "browser" 使用 playwright
CRAWLER_MODE = "static"

# 数据缺失最大向前填充天数
MAX_FILL_DAYS = 7

# 各周期 K 线最小有效天数
MIN_DAYS_FOR_CANDLE = 1          # 月K默认
MIN_DAYS_FOR_WEEKLY_CANDLE = 3   # 周K
MIN_DAYS_FOR_QUARTERLY_CANDLE = 10  # 季K

# 请求延迟范围（秒）
REQUEST_DELAY_MIN = 5
REQUEST_DELAY_MAX = 15

# 请求超时（秒）
REQUEST_TIMEOUT = 30

# 静态爬虫 User-Agent 列表
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:126.0) Gecko/20100101 Firefox/126.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36 Edg/125.0.0.0",
]

# 默认监控产品列表（支持多型号，children 为子型号数组）
DEFAULT_PRODUCTS = [
    {"name": "RTX 4060 Ti", "category": "显卡", "keyword": "RTX 4060 Ti", "children": [
        {"name": "七彩虹 RTX 4060 Ti Ultra W", "category": "显卡", "keyword": "七彩虹 4060 Ti Ultra"},
        {"name": "华硕 RTX 4060 Ti Dual", "category": "显卡", "keyword": "华硕 4060 Ti Dual"},
    ]},
    {"name": "英特尔 i5-13600KF", "category": "CPU", "keyword": "i5-13600KF", "children": [
        {"name": "英特尔 i5-13600KF 盒装", "category": "CPU", "keyword": "i5-13600KF 盒装"},
        {"name": "英特尔 i5-13600KF 散片", "category": "CPU", "keyword": "i5-13600KF 散片"},
    ]},
    {"name": "金士顿 DDR4 16G 3200", "category": "内存", "keyword": "金士顿 16G 3200"},
    {"name": "三星 980 PRO 1TB", "category": "SSD", "keyword": "三星 980 PRO"},
    {"name": "航嘉 WD650K", "category": "电源", "keyword": "航嘉 650W"},
]

# 多数据源配置：每个分类可配置多个平台，爬虫会依次尝试
# name: 平台显示名  url: 搜索URL模板({keyword}替换)  parser: 解析器标识，null 表示暂未实现
# 当前已实现爬虫的平台: xianyu, jd, pdd (占位实现)
# 其他平台保留接口，后续可逐个补充解析逻辑
DATA_SOURCES = {
    "显卡": [
        {"name": "京东", "url": "https://search.jd.com/Search?keyword={keyword}", "parser": "jd"},
        {"name": "淘宝", "url": "https://s.taobao.com/search?q={keyword}", "parser": None},
        {"name": "拼多多", "url": "https://mobile.yangkeduo.com/search_result.html?search_key={keyword}", "parser": "pdd"},
        {"name": "闲鱼", "url": "https://s.2.taobao.com/list?q={keyword}", "parser": "xianyu"},
        {"name": "苏宁易购", "url": "https://search.suning.com/{keyword}/", "parser": None},
        {"name": "国美在线", "url": "https://search.gome.com.cn/search?q={keyword}", "parser": None},
        {"name": "亚马逊中国", "url": "https://www.amazon.cn/s?k={keyword}", "parser": None},
        {"name": "抖音电商", "url": "https://www.douyin.com/search/{keyword}", "parser": None},
        {"name": "快手电商", "url": "https://www.kuaishou.com/search/{keyword}", "parser": None},
        {"name": "转转", "url": "https://www.zhuanzhuan.com/search?keyword={keyword}", "parser": None},
        {"name": "什么值得买", "url": "https://search.smzdm.com/?c=home&s={keyword}", "parser": None},
        {"name": "慢慢买", "url": "https://www.manmanbuy.com/search.aspx?keyword={keyword}", "parser": None},
        {"name": "分期乐", "url": "https://www.fenqile.com/search?keyword={keyword}", "parser": None},
        {"name": "拍拍", "url": "https://www.paipai.com/search?keyword={keyword}", "parser": None},
        {"name": "微星官方商城", "url": "https://store.msi.com/search?q={keyword}", "parser": None},
        {"name": "华硕官方商城", "url": "https://www.asus.com.cn/search?q={keyword}", "parser": None},
        {"name": "京东国际", "url": "https://global.jd.com/search?keyword={keyword}", "parser": None},
    ],
    "CPU": [
        {"name": "京东", "url": "https://search.jd.com/Search?keyword={keyword}", "parser": "jd"},
        {"name": "淘宝", "url": "https://s.taobao.com/search?q={keyword}", "parser": None},
        {"name": "拼多多", "url": "https://mobile.yangkeduo.com/search_result.html?search_key={keyword}", "parser": "pdd"},
        {"name": "闲鱼", "url": "https://s.2.taobao.com/list?q={keyword}", "parser": "xianyu"},
        {"name": "苏宁易购", "url": "https://search.suning.com/{keyword}/", "parser": None},
        {"name": "国美在线", "url": "https://search.gome.com.cn/search?q={keyword}", "parser": None},
        {"name": "转转", "url": "https://www.zhuanzhuan.com/search?keyword={keyword}", "parser": None},
        {"name": "什么值得买", "url": "https://search.smzdm.com/?c=home&s={keyword}", "parser": None},
        {"name": "慢慢买", "url": "https://www.manmanbuy.com/search.aspx?keyword={keyword}", "parser": None},
        {"name": "分期乐", "url": "https://www.fenqile.com/search?keyword={keyword}", "parser": None},
    ],
    "内存": [
        {"name": "京东", "url": "https://search.jd.com/Search?keyword={keyword}", "parser": "jd"},
        {"name": "淘宝", "url": "https://s.taobao.com/search?q={keyword}", "parser": None},
        {"name": "拼多多", "url": "https://mobile.yangkeduo.com/search_result.html?search_key={keyword}", "parser": "pdd"},
        {"name": "闲鱼", "url": "https://s.2.taobao.com/list?q={keyword}", "parser": "xianyu"},
        {"name": "苏宁易购", "url": "https://search.suning.com/{keyword}/", "parser": None},
        {"name": "转转", "url": "https://www.zhuanzhuan.com/search?keyword={keyword}", "parser": None},
        {"name": "什么值得买", "url": "https://search.smzdm.com/?c=home&s={keyword}", "parser": None},
        {"name": "拍拍", "url": "https://www.paipai.com/search?keyword={keyword}", "parser": None},
    ],
    "SSD": [
        {"name": "京东", "url": "https://search.jd.com/Search?keyword={keyword}", "parser": "jd"},
        {"name": "淘宝", "url": "https://s.taobao.com/search?q={keyword}", "parser": None},
        {"name": "拼多多", "url": "https://mobile.yangkeduo.com/search_result.html?search_key={keyword}", "parser": "pdd"},
        {"name": "闲鱼", "url": "https://s.2.taobao.com/list?q={keyword}", "parser": "xianyu"},
        {"name": "苏宁易购", "url": "https://search.suning.com/{keyword}/", "parser": None},
        {"name": "转转", "url": "https://www.zhuanzhuan.com/search?keyword={keyword}", "parser": None},
        {"name": "什么值得买", "url": "https://search.smzdm.com/?c=home&s={keyword}", "parser": None},
        {"name": "慢慢买", "url": "https://www.manmanbuy.com/search.aspx?keyword={keyword}", "parser": None},
    ],
    "电源": [
        {"name": "京东", "url": "https://search.jd.com/Search?keyword={keyword}", "parser": "jd"},
        {"name": "淘宝", "url": "https://s.taobao.com/search?q={keyword}", "parser": None},
        {"name": "拼多多", "url": "https://mobile.yangkeduo.com/search_result.html?search_key={keyword}", "parser": "pdd"},
        {"name": "闲鱼", "url": "https://s.2.taobao.com/list?q={keyword}", "parser": "xianyu"},
        {"name": "苏宁易购", "url": "https://search.suning.com/{keyword}/", "parser": None},
        {"name": "转转", "url": "https://www.zhuanzhuan.com/search?keyword={keyword}", "parser": None},
        {"name": "什么值得买", "url": "https://search.smzdm.com/?c=home&s={keyword}", "parser": None},
    ],
}

# 各平台名称映射（短名→中文显示名）
PLATFORM_NAMES = {
    "xianyu": "闲鱼",
    "jd": "京东",
    "taobao": "淘宝",
    "pdd": "拼多多",
    "suning": "苏宁易购",
    "gome": "国美在线",
    "amazon": "亚马逊中国",
    "douyin": "抖音电商",
    "kuaishou": "快手电商",
    "zhuanzhuan": "转转",
    "smzdm": "什么值得买",
    "manmanbuy": "慢慢买",
    "fenqile": "分期乐",
    "paipai": "拍拍",
    "msi_store": "微星官方商城",
    "asus_store": "华硕官方商城",
    "jd_global": "京东国际",
    "crawl": "爬虫",
    "sample": "样例",
    "manual": "手动",
    "fill": "填充",
}

# 各平台折线图颜色
PLATFORM_COLORS = {
    # 主流电商
    "jd": "#f85149",
    "taobao": "#ff6b35",
    "pdd": "#58a6ff",
    "suning": "#ffc107",
    "gome": "#d32f2f",
    "amazon": "#1a73e8",
    "douyin": "#00d4aa",
    "kuaishou": "#ff4906",
    # 非主流/二手/垂直
    "xianyu": "#f0a500",
    "zhuanzhuan": "#4caf50",
    "smzdm": "#e53935",
    "manmanbuy": "#2196f3",
    "fenqile": "#9c27b0",
    "paipai": "#78909c",
    "msi_store": "#1e1e1e",
    "asus_store": "#0d47a1",
    "jd_global": "#c62828",
    # 系统来源
    "crawl": "#58a6ff",
    "manual": "#3fb950",
    "sample": "#8b949e",
    "fill": "#484f58",
}

# 各平台图标（Unicode 字符）
PLATFORM_ICONS = {
    "jd": "🔴",
    "taobao": "🟠",
    "pdd": "🔵",
    "suning": "🟡",
    "gome": "🟤",
    "amazon": "🌐",
    "douyin": "🟢",
    "kuaishou": "🟠",
    "xianyu": "🟡",
    "zhuanzhuan": "🟢",
    "smzdm": "📉",
    "manmanbuy": "📊",
    "fenqile": "🟣",
    "paipai": "⚫",
    "msi_store": "🏪",
    "asus_store": "🏪",
    "jd_global": "🌍",
    "crawl": "🤖",
    "manual": "📝",
    "sample": "📄",
    "fill": "⬜",
}

# 是否在初始化数据库时插入样例数据
SAMPLE_DATA = True

# 样例数据模拟的平台列表（取所有已配置 parser 不为 null 的平台 + 额外主流平台）
SAMPLE_PLATFORMS = [
    "jd", "taobao", "pdd", "xianyu", "suning", "gome", "amazon",
    "douyin", "kuaishou", "zhuanzhuan", "smzdm", "manmanbuy",
    "fenqile", "paipai", "msi_store", "asus_store", "jd_global",
]

# Flask 配置
FLASK_HOST = "127.0.0.1"
FLASK_PORT = 5000
FLASK_DEBUG = False

# 价格清洗：各分类价格范围 [min, max] (单位: 元)
PRICE_RANGES = {
    "显卡": [500, 50000],
    "CPU": [200, 30000],
    "内存": [50, 5000],
    "SSD": [100, 8000],
    "电源": [50, 3000],
}

# 动态均值偏差阈值 (±百分比)
PRICE_MEAN_DEVIATION = 0.50

# ====================================================================
#  数据采集系统（Data Collector）配置
# ====================================================================

# 数据采集管道运行间隔（分钟）
COLLECTOR_INTERVAL_MINUTES = 60

# 启用 Fetcher 的平台列表（白名单，空列表表示全部启用）
# 只在白名单中的平台才会被 Pipeline 调用。当列表为空时，所有已注册的 Fetcher 均启用。
COLLECTOR_ENABLED_SOURCES = []

# 采集时尝试的价格数量上限（超过此数量的候选价格将被截取）
COLLECTOR_MAX_CANDIDATES = 30

# Fetcher 全局超时（秒）
COLLECTOR_FETCH_TIMEOUT = 60

# 是否启用 Playwright 浏览器模式（某些平台需要）
# True = 使用浏览器渲染，False = 使用静态 requests
COLLECTOR_HEADLESS = True

# ====================================================================
#  平台 Cookie 配置
#  用户需在浏览器中登录对应网站，通过开发者工具 Application → Cookies
#  获取所需字段值，填入下方对应平台。
#
#  获取步骤:
#   1. 在浏览器中登录目标网站（如 https://www.jd.com）
#   2. 按 F12 打开开发者工具
#   3. 切换到 Application（或"应用"）选项卡
#   4. 左侧选择 Cookies → 对应域名
#   5. 找到所需字段名（如 pt_key、pt_pin），复制值到下方
#
#  如果值为 None 或包含"在此填入"，Fetcher 会跳过 Cookie 注入，
#  以无登录模式运行并给出日志提示。
# ====================================================================
COOKIES = {
    "jd": {
        "light_key": "AASBKE7rOxgWQzi",
        "pt_pin": "jd_4338579350c33",
    },
    "xianyu": {
        # 闲鱼与淘宝共用 Cookie（同属阿里系，域名 s.2.taobao.com）
        # 需从 s.2.taobao.com 或 taobao.com 域名下获取
    },
    "taobao": {
        # 需从 taobao.com 域名下获取
    },
    "pdd": {
        # 需从 pinduoduo.com 或 yangkeduo.com 域名下获取
    },
    "suning": {
        # 需从 suning.com 域名下获取
    },
    "gome": {
        # 需从 gome.com.cn 域名下获取
    },
    "amazon": {
        # 需从 amazon.cn 域名下获取
    },
    "douyin": {
        # 需从 douyin.com 域名下获取
    },
    "kuaishou": {
        # 需从 kuaishou.com 域名下获取
    },
    "zhuanzhuan": {
        # 需从 zhuanzhuan.com 域名下获取
    },
    "smzdm": {
        # 需从 smzdm.com 域名下获取
    },
    "manmanbuy": {
        # 需从 manmanbuy.com 域名下获取
    },
    "fenqile": {
        # 需从 fenqile.com 域名下获取
    },
    "paipai": {
        # 需从 paipai.com 域名下获取
    },
    "msi_store": {
        # 需从 store.msi.com 域名下获取
    },
    "asus_store": {
        # 需从 asus.com.cn 域名下获取
    },
    "jd_global": {
        # 与京东共用 Cookie（同属 jd.com 域名体系）
    },
}
