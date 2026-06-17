# 🖥️ 装机配件价格看板

> 多平台电脑装机配件价格监控看板 — 支持多平台价格折线对比、周/月/季 K 线分析、平台筛选、中英文切换。

[![Python](https://img.shields.io/badge/Python-3.8+-blue?logo=python)](https://python.org)
[![Flask](https://img.shields.io/badge/Flask-2.0+-black?logo=flask)](https://flask.palletsprojects.com)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

---

## 📋 功能特性

| 特性 | 说明 |
|------|------|
| 📈 **多平台折线对比** | 同一产品在不同平台的历史价格走势叠加展示，支持显示/隐藏单条折线 |
| 🕯️ **周/月/季 K 线** | 基于 TradingView Lightweight Charts，提供周K、月K、季K三种周期视图 |
| 🔍 **平台筛选** | 全选/取消全选，勾选控制折线显示，联动 K 线数据源切换 |
| 🌐 **中英文切换** | 一键切换界面语言，方便国际化使用 |
| 🤖 **独立数据采集系统** | Pipeline + Fetcher 架构，异常隔离，单个平台失败不影响其他平台 |
| 💰 **全网最低价汇总** | 每日自动取各平台最低价，一眼掌握最优渠道 |
| 🧹 **价格清洗** | 范围校验 + 动态均值偏差检测，自动过滤异常价格 |
| 📦 **17 个平台样例数据** | 京东、淘宝、拼多多、闲鱼、苏宁、国美、亚马逊中国等，开箱即体验 |

## 🛠️ 技术栈

- **后端** — Python Flask (RESTful API) + SQLite (WAL 模式)
- **前端** — Lightweight Charts (TradingView 官方 K 线库) + 原生 JavaScript (IIFE 架构)
- **爬虫** — requests (静态模式) / Playwright (浏览器模式)
- **样式** — 自定义 CSS (仿 GitHub Dark 主题配色)

## 🚀 本地运行

### 前置要求

- Python >= 3.8
- SQLite >= 3.24.0（支持 UPSERT）
- pip

### 步骤

```bash
# 1. 克隆项目
git clone <your-repo-url> pcwork
cd pcwork

# 2. 安装依赖
pip install -r requirements.txt

# 3. 初始化数据库（含样例数据，开箱可用）
python models.py

# 4. 启动 Flask 服务
python app.py
```

访问 **http://127.0.0.1:5000** 即可使用。

### 运行爬虫（可选）

爬虫是独立进程，与 Web 服务解耦，可由 cron 或任务计划程序定时触发：

```bash
python crawler.py
```

或使用新的数据采集管道：

```bash
python -m data_collector.pipeline
```

### 环境 & 自检

```bash
python check_env.py    # 检查运行环境
python check_self.py   # 深度自检（API / 数据库 / 文件完整性）
```

## 🔐 配置京东/闲鱼 Cookie

京东和闲鱼对未登录访问限制严格，需配置有效 Cookie 才能正常抓取。

**获取步骤：**

1. 在浏览器中登录目标网站（如 [京东](https://www.jd.com)）
2. 按 `F12` 打开开发者工具
3. 切换到 **Application**（应用）选项卡
4. 左侧选择 **Cookies** → 对应域名
5. 找到所需字段，复制值

**在 `config.py` 的 `COOKIES` 字典中填入：**

```python
# config.py

COOKIES = {
    "jd": {
        "pt_pin": "jd_xxxxxxx",      # 你的京东账号标识
        "pt_key": "AAJxxxxx...",     # 你的京东登录密钥
    },
    "xianyu": {
        # 闲鱼与淘宝共用 Cookie（阿里系）
        # 需从 s.2.taobao.com 或 taobao.com 域名下获取
        "cookie": "你的Cookie字符串",
    },
}
```

> ⚠️ Cookie 有有效期，过期后需重新获取。无需登录的平台可保持空字典，Fetcher 会以静默模式运行。

## 📁 项目结构

```
pcwork/
├── app.py                           # Flask 主应用（数据展示 API，不含爬虫）
├── config.py                        # 集中配置（产品、平台、Cookie、爬虫参数）
├── models.py                        # 数据库操作 + K 线聚合逻辑（~955 行）
├── crawler.py                       # 爬虫脚本（独立进程，Web 解耦）
├── check_self.py                    # 深度自检脚本
├── check_env.py                     # 环境检查脚本
├── requirements.txt                 # Python 依赖
├── prompt_dev.md                    # AI 开发上下文文档
│
├── data_collector/                  # 数据采集系统
│   ├── pipeline.py                  # 管道编排：遍历产品 → 调用 Fetcher → 清洗 → 入库
│   ├── scheduler.py                 # 定时调度器
│   ├── cleaner.py                   # 价格清洗（范围校验、均值偏差检测）
│   ├── fetchers/
│   │   ├── base.py                  # Fetcher 基类 + FetchError
│   │   ├── jd_fetcher.py            # 京东 Fetcher（静态 + Cookie 注入）
│   │   ├── xianyu_fetcher.py        # 闲鱼 Fetcher
│   │   ├── cookie_utils.py          # Cookie 注入工具
│   │   └── __init__.py              # Fetcher 注册表
│   └── __init__.py
│
├── templates/
│   └── index.html                   # 前端单页面应用（~1034 行，含所有 JS）
│
├── static/
│   ├── style.css                    # 主样式表（仿 GitHub Dark 主题）
│   └── lightweight-charts.standalone.production.js  # Lightweight Charts 库
│
├── static/                          # 其他静态资源
├── gpu_prices.db                    # SQLite 数据库（含样例数据）
├── crawler.log                      # 爬虫日志
├── app.log                          # Web 服务日志
├── setup.sh / setup.bat             # 一键配置脚本
└── README.md                        # 本文件
```

## 📊 API 接口一览

所有 API 返回 JSON 格式 `{"code": 0, "data": ...}`（`code=0` 表示成功）。

| 路由 | 参数 | 说明 | 缓存 |
|------|------|------|------|
| `GET /` | — | 主页面（模板渲染） | — |
| `GET /api/products` | — | 所有活跃产品（含 children 嵌套结构） | 1h |
| `GET /api/sources` | — | 已配置平台列表（含颜色/图标/has_data） | — |
| `GET /api/best_price` | — | 各产品最新日最低价及来源 | 5min |
| `GET /api/last_crawl` | — | 最后一次爬虫记录 | — |
| `GET /api/kdata` | `product_id`, `type`(weekly/monthly/quarterly), `limit` | 聚合 K 线（全平台最低价 OHLC） | 15min |
| `GET /api/platform_series` | `product_id`, `days` | 各平台收盘价序列（折线图数据） | — |
| `GET /api/platform_kline` | `product_id`, `source`, `type` | 指定平台 K 线数据 | 15min |
| `GET /api/daily_detail` | `product_id`, `date` | 某日各平台价格明细 | — |

## ⚠️ 已知限制

1. **京东/闲鱼爬虫需要有效 Cookie** — 反爬严格时 Cookie 也会失效，需定期更新
2. **爬虫 parser 为占位实现** — `_parse_jd` / `_parse_xianyu` / `_parse_pdd` 均返回 `None`，目前依赖 `SAMPLE_DATA=True` 生成的样例数据运行，真实抓取需自行实现解析逻辑
3. **无自动化测试** — 仅有 `check_self.py` 集成测试，无单元测试
4. **移动端适配不完善** — 有汉堡菜单但图表在小屏上体验有限
5. **无数据导出功能** — 暂不支持 CSV/Excel 导出
6. **产品管理无 UI** — 添加/删除产品需编辑 `config.py`

## 🔮 未来规划

- **P0** — 实现各平台真实价格解析、反爬策略增强（代理轮换）
- **P1** — 价格预警通知、历史数据导出、产品搜索筛选
- **P2** — 图表主题切换、移动端适配优化、时间范围选择器
- **P3** — 单元测试（pytest）、Docker 部署、GitHub Actions 定时爬虫

## 📄 License

本项目基于 **MIT License** 开源 — 详见 [LICENSE](LICENSE) 文件。

---

## 💬 变更记录

每次代码变动后，建议运行以下命令记录日志：

**Windows:**
```batch
record_change.bat "改动描述"
```

**Linux/macOS:**
```bash
./record_change.sh "改动描述"
```

日志自动追加到 `changelog.md` 顶部。
