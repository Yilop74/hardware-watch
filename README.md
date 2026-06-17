# 🖥️ 装机配件价格看板

> 多平台电脑装机配件价格监控看板 — 支持多平台价格折线对比、周/月/季 K 线分析、平台筛选、中英文切换。
> ~~以及作者被价格波动逼疯之后的精神寄托~~

[![Python](https://img.shields.io/badge/Python-3.8+-blue?logo=python)](https://python.org)
[![Flask](https://img.shields.io/badge/Flask-2.0+-black?logo=flask)](https://flask.palletsprojects.com)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Bug Fixes](https://img.shields.io/badge/Bugs-Fixed-brightgreen)](#-开发历程)
[![AI Pulled Allnighters](https://img.shields.io/badge/AI-熬秃了-ff69b4)](#-开发历程)

---

## 🌱 项目起源

事情要从我想买一张 **RTX 4060 Ti** 说起。

那是一个普通的夜晚，我打开了京东、淘宝、拼多多、闲鱼……四五个标签页来回切，手动记价格，做个 Excel 表格，试图找到历史最低价。然后我发现——**我疯了**。

- 京东今天 2799，明天 2999，后天 2699 —— 什么鬼，当炒股呢？
- 闲鱼的价格更是玄学，同一个型号，有人挂 2200 当传家宝，有人挂 1800 说"急出"。
- 拼多多的百亿补贴就像薛定谔的猫——你不点开，永远不知道它今天是不是真香。

我盯着满屏的浏览器标签页，陷入沉思：**为什么没有一个工具，能自动帮我盯着所有平台的价格，还画成 K 线图让我抄底？**

问了一圈朋友，答曰："你不会自己写一个吗？"

好，我写。

于是就有了这个项目 —— 一个（本来只是想蹲个好价、结果越写越起劲的）装机配件价格看板。

## 🎢 开发历程

这玩意儿看着简单，实际上是一条 **"我跟 AI 反复拉扯、修 bug 修到怀疑人生"** 的不归路。

**第一阶段：蜜月期**

> "AI 好厉害，我描述一下需求它就直接给我生成了一个 Flask 项目！什么神仙！"
>
> 5 分钟后 —— 页面跑起来了，表格能显示数据了，我觉得我就是天才。

**第二阶段：残酷现实**

> 折线图不显示 → 排查 3 小时 → 发现是 `totalVisibleLineCount is not defined` → 修好了。
>
> K 线图时间格式报错 → 排查 2 小时 → 发现季K的日期写了个 `"2026-Q2"`，Lightweight Charts 不认 → 改成 `"2026-04-01"` 好了。
>
> 页面无限刷屏 → 排查 4 小时 → 发现 `loadPlatformSeries` 没有一个防并发锁，它在疯狂地自己调用自己 → 加了个 `_loadingPlatformSeries` 守卫 → 世界清静了。

**第三阶段：面对疾风**

> 爬虫写好了，跑起来，京东反爬："您的请求已被拦截。"
>
> 加 Cookie，再跑，京东反爬："请滑动验证。"
>
> 上 Playwright 浏览器模式，再跑，京东反爬："2026-06 更新：京东对搜索页和商品详情页实施了严格的反爬策略。"
>
> **行叭。** 我承认打不过。现在爬虫的 parser 里全写着 `return None`，老老实实依赖样例数据运行。

**第四阶段：佛系**

> 现在项目能跑了，数据是模拟的，图表是好看了，爬虫还在被京东暴打。
>
> 但至少 —— **页面真的能展示 K 线了！** 还能切换周K月K季K！还能中英文切换！还能勾选平台筛选！我很满意！😇

## ✨ 功能特性

| 特性 | 说明 |
|------|------|
| 📈 **多平台折线对比** | 同一产品在不同平台的历史价格走势叠加展示，想看哪个看哪个，不想看的关掉 |
| 🕯️ **周/月/季 K 线** | 基于 TradingView Lightweight Charts，周K、月K、季K任你切换——买电脑配件也能体验炒股的感觉 |
| 🔍 **平台筛选 + K线联动** | 勾选/取消平台折线，K 线自动跟着切，比遥控器还听话 |
| 🌐 **中英文一键切换** | 点击按钮秒切语言，外国朋友看了都说好 |
| 🤖 **独立数据采集系统** | Pipeline + Fetcher 架构，一个平台挂了不影响其他平台——不会因为京东反爬就把闲鱼也带崩 |
| 💰 **全网最低价汇总** | 每天自动把各平台最低价拉出来溜溜，一眼看穿哪个渠道最香 |
| 🧹 **价格清洗** | 范围校验 + 动态均值偏差检测，自动扔掉离谱的价格——标价 99999 的"镇店之宝"爬进来也没用 |
| 📦 **17 个平台样例数据** | 京东、淘宝、拼多多、闲鱼、苏宁、国美、亚马逊中国……开箱即体验。虽然数据是假的，但快乐是真的 |

## 🛠️ 技术栈

- **后端** — Python Flask (RESTful API) + SQLite (WAL 模式)
- **前端** — Lightweight Charts (TradingView 官方 K 线库) + 原生 JavaScript (IIFE 架构)
- **爬虫** — requests (静态模式，被京东暴打中) / Playwright (浏览器模式，备胎)
- **样式** — 自定义 CSS (仿 GitHub Dark 主题配色，护眼又好看)

## 🚀 本地运行

### 前置要求

- Python >= 3.8
- SQLite >= 3.24.0（支持 UPSERT，就是那个能防止重复写入的牛逼功能）
- pip

### 步骤

```bash
# 1. 克隆项目
git clone <your-repo-url> pcwork
cd pcwork

# 2. 装依赖（如果有报错，可能是网络问题，换国内源试试）
pip install -r requirements.txt

# 3. 初始化数据库（自带样例数据，开箱即用，不用爬虫也能看）
python models.py

# 4. 启动！
python app.py
```

打开浏览器访问 **http://127.0.0.1:5000**，恭喜你，你已经拥有了一个（数据是假的但是很好看的）配件价格看板。

### 运行爬虫（可选，不建议抱太大期望）

爬虫是独立进程，跟 Web 服务互不干扰，你可以用 cron（Linux）或任务计划程序（Windows）定时跑：

```bash
python crawler.py
```

或者试试新的数据采集管道——比旧爬虫优雅一些，但依然打不过京东的反爬：

```bash
python -m data_collector.pipeline
```

### 环境 & 自检

```bash
python check_env.py    # 检查环境对不对
python check_self.py   # 深度自检——API、数据库、文件完整性全查一遍
```

## 🔐 配置京东/闲鱼 Cookie

京东和闲鱼反爬很凶，不登录基本啥也爬不到。你需要搞到有效的 Cookie 喂给程序。

**获取步骤（以京东为例）：**

1. 在浏览器里登录 [京东](https://www.jd.com)（手机扫码也行）
2. 按 `F12` 打开开发者工具（不会？没关系，大家一开始都不会）
3. 点 **Application**（应用）选项卡
4. 左边找到 **Cookies** → `jd.com`
5. 找到 `pt_pin` 和 `pt_key`，把值复制出来

**在 `config.py` 的 `COOKIES` 字典里填进去：**

```python
# config.py

COOKIES = {
    "jd": {
        "pt_pin": "jd_xxxxxxx",      # 你的京东号
        "pt_key": "AAJxxxxx...",     # 你的登录密钥
    },
    "xianyu": {
        # 闲鱼跟淘宝是一家人（阿里系），要去 s.2.taobao.com 域名下找 Cookie
        "cookie": "你的Cookie字符串",
    },
}
```

> ⚠️ Cookie 会过期，大概过几周就得重新搞一次。不用慌，过期了 Fetcher 会安静地躺平，不会报错炸你一脸。

## 📁 项目结构

```
pcwork/
├── app.py                           # Flask 主应用（只做展示，不掺和爬虫）
├── config.py                        # 宇宙中心——所有配置都在这里
├── models.py                        # 数据库 + K 线聚合（955 行，是项目最卷的文件）
├── crawler.py                       # 旧版爬虫（独立进程，跟 Web 互不打扰）
├── check_self.py                    # 深度自检——哪里坏了查哪里
├── check_env.py                     # 环境检查——看看你缺不缺包
├── requirements.txt                 # 依赖清单
├── prompt_dev.md                    # AI 队友的备忘录（每次对话先读这个）
│
├── data_collector/                  # 数据采集系统（比旧爬虫高级一点）
│   ├── pipeline.py                  # 调度中心：遍历产品 → 调 Fetcher → 清洗 → 入库
│   ├── scheduler.py                 # 定时任务调度器
│   ├── cleaner.py                   # 价格清洗——扔掉那些离谱的标价
│   ├── fetchers/
│   │   ├── base.py                  # Fetcher 基类（所有爬虫的爸爸）
│   │   ├── jd_fetcher.py            # 京东 Fetcher（已知当前打不过反爬）
│   │   ├── xianyu_fetcher.py        # 闲鱼 Fetcher
│   │   ├── cookie_utils.py          # Cookie 注入工具
│   │   └── __init__.py              # Fetcher 注册表
│   └── __init__.py
│
├── templates/
│   └── index.html                   # 前端主场（~1034 行 HTML + JS，全村的希望）
│
├── static/
│   ├── style.css                    # 样式表（护眼配色的灵魂）
│   └── lightweight-charts.standalone.production.js  # K 线库，没它啥也画不了
│
├── gpu_prices.db                    # 数据库文件（样例数据住在这里）
├── crawler.log                      # 爬虫运行日志
├── app.log                          # Web 服务日志
├── setup.sh / setup.bat             # 一键配置脚本（懒人福音）
├── LICENSE                          # MIT 许可证
└── README.md                        # 就是你现在看的这个
```

## 📊 API 接口一览

所有 API 返回 JSON 格式 `{"code": 0, "data": ...}`（`code=0` = 一切正常）。

| 路由 | 参数 | 说明 | 缓存 |
|------|------|------|------|
| `GET /` | — | 主页面（你看到的那一页） | — |
| `GET /api/products` | — | 所有产品列表（父子层级都给你） | 1h |
| `GET /api/sources` | — | 所有平台列表（带颜色、图标、有没有数据） | — |
| `GET /api/best_price` | — | 各产品最新日最低价 + 来自哪个平台 | 5min |
| `GET /api/last_crawl` | — | 最后一次爬虫是啥时候跑的 | — |
| `GET /api/kdata` | `product_id`, `type`, `limit` | 全平台聚合 K 线（取各平台最低价算 OHLC） | 15min |
| `GET /api/platform_series` | `product_id`, `days` | 各平台收盘价折线数据 | — |
| `GET /api/platform_kline` | `product_id`, `source`, `type` | 指定平台的 K 线 | 15min |
| `GET /api/daily_detail` | `product_id`, `date` | 某天各平台的价格明细 | — |

## ⚠️ 已知限制（诚实面对自己）

1. **京东/闲鱼爬虫需要有效 Cookie** —— 而且有了 Cookie 也不一定能跑，反爬太卷了
2. **爬虫 parser 全写了 `return None`** —— `_parse_jd` / `_parse_xianyu` / `_parse_pdd` 全是占位符。项目目前靠 `SAMPLE_DATA=True` 生成的样例数据撑着，面子上过得去
3. **没有自动化测试** —— 只有 `check_self.py` 这一个集成测试，没写单元测试，别问，问就是懒
4. **移动端适配约等于没有** —— 虽然有汉堡菜单，但图表在小屏上挤成一团，建议用电脑打开
5. **不能导出数据** —— 想导 CSV/Excel？暂时只能对着屏幕手动抄
6. **加产品要改代码** —— 没有管理 UI，想加个新品得去 `config.py` 里手动写

## 🙏 求助（认真脸）

我知道看到这里的有缘人里，一定有爬虫大佬。

现在的状况是：

- **京东**：反爬越来越狠，搜索接口经常被拦。目前 Fetcher 已经写了 Cookie 注入、请求头伪装、Playwright 浏览器模式——**还是打不过**。偶尔能爬到几条，大部分时间 `return None`。
- **闲鱼**：阿里系的防护也不是吃素的。
- **拼多多**：同上。

如果你有经验，求指点一下 🙇

- 代理池怎么搭比较好？
- 有没有什么低调的爬取姿势推荐？
- 或者……干脆放弃这些平台，只用公开 API？

欢迎提 Issue、PR，或者直接来评论区骂醒我。

**救救孩子的爬虫叭！** 🥺

## 🔮 未来规划

- **P0** — 把爬虫搞起来（求大佬带）
- **P1** — 价格预警（跌破目标价发通知）、历史数据导出 CSV、产品搜索筛选
- **P2** — 暗色/亮色主题切换、移动端适配、时间范围选择器
- **P3** — 单元测试（pytest）、Docker 部署、GitHub Actions 定时爬虫

## 📄 License

本项目基于 **MIT License** 开源 —— 随便用，随便改，只是别怪我说"爬虫可能跑不起来"我没提醒你 😅

详见 [LICENSE](LICENSE) 文件。

---

## 💬 变更记录

每次改完代码，建议顺手记一笔：

**Windows:**
```batch
record_change.bat "今天改了啥"
```

**Linux/macOS:**
```bash
./record_change.sh "今天改了啥"
```

日志会追加到 `changelog.md` 顶部，方便以后考古。
