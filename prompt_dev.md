# 装机配件价格看板 - 项目开发摘要

> 生成时间: 2026-06-12
> 此文件由 `prompt_dev.md` 工具链维护，每次新对话时可作为核心上下文使用。

---

## 一、项目简介

多平台电脑装机配件价格监控看板。爬取京东、淘宝、拼多多、闲鱼等多个平台的价格，提供折线图（多平台比对）和 K 线图（周/月/季 OHLC）展示。

**启动命令：**
```bash
# 启动 Web 服务
python app.py
# 访问 http://127.0.0.1:5000

# 运行爬虫（独立进程，由 cron 触发）
python crawler.py

# 运行自检
python check_self.py

# 环境检查
python check_env.py
```

**技术栈：** Python 3.8+ / Flask / SQLite / LightweightCharts（前端图表）/ requests

---

## 二、数据表结构 (SQLite)

### products 表
```sql
CREATE TABLE IF NOT EXISTS products (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    category    TEXT NOT NULL,
    keyword     TEXT NOT NULL,
    is_active   INTEGER NOT NULL DEFAULT 1,
    created_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    parent_id   INTEGER DEFAULT NULL,     -- 层级的父产品 ID，NULL 表示顶层
    UNIQUE(name, category)
);
```

### price_records 表
```sql
CREATE TABLE IF NOT EXISTS price_records (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id  INTEGER NOT NULL,
    price       REAL,
    source      TEXT NOT NULL DEFAULT 'crawl',   -- 平台标识：xianyu/jd/pdd/taobao...
    crawl_date  TEXT NOT NULL,                   -- 日期 %Y-%m-%d
    created_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (product_id) REFERENCES products(id)
);

-- 复合唯一索引（支持多平台每天多条记录）
CREATE UNIQUE INDEX IF NOT EXISTS idx_price_records_product_date_source
    ON price_records(product_id, crawl_date, source);
```

---

## 三、后端 API 接口列表

所有接口以 `GET` 方式请求，返回 JSON 格式 `{"code": 0, "data": ...}`。code=0 表示成功。

| 路由 | 参数 | 说明 | 缓存 |
|------|------|------|------|
| `GET /` | — | 主页面（模板渲染） | — |
| `GET /api/products` | — | 返回所有活跃产品（含 children 嵌套结构） | 1h |
| `GET /api/sources` | — | 返回所有已配置（或数据中存在）的平台列表，含 id/name/color/icon/has_data | — |
| `GET /api/best_price` | — | 返回每个产品最新日期的最低价格及来源 | 5min |
| `GET /api/last_crawl` | — | 返回最后一次爬虫记录的时间和来源 | — |
| `GET /api/kdata` | `product_id`, `type`(weekly/monthly/quarterly), `limit`(可选) | 聚合 K 线（所有平台最低价聚合 OHLC） | 15min |
| `GET /api/platform_series` | `product_id`, `days`(可选, 默认 90) | 各平台的收盘价序列（折线图数据） | — |
| `GET /api/platform_kline` | `product_id`, `source`, `type`(weekly/monthly/quarterly) | 指定平台的 K 线数据 | 15min |
| `GET /api/daily_detail` | `product_id`, `date` | 某产品某日各平台价格明细 | — |

**K 线聚合逻辑（`models.py`）：**
- `fetch_kdata`: 按日期取各平台最低价为代表 close，同日最高全平台最高价、最低全平台最低价
- `fill_missing`: 向前最多 MAX_FILL_DAYS=7 天查找最近有效数据填充
- `_aggregate_k`: 按周期(weekly/monthly/quarterly) 分组 → 检查有效天数阈值 → 计算 OHLC
- `_aggregate_k_by_source`: 与上面相同逻辑，但基于单个平台而非全平台聚合
- 有效天数不足时，该 K 线蜡烛返回 open/high/low/close 全为 null

**time 返回格式：**
- 周K: `"YYYY-MM-DD"`（该周周一日期）
- 月K: `"YYYY-MM"`（LightweightCharts 原生支持）
- 季K: `"YYYY-MM-DD"`（该季度第一天，如 `"2026-04-01"`）

---

## 四、前端核心 JS 函数

所有 JS 代码在 `templates/index.html` 的 IIFE 中。使用 LightweightCharts 绘制图表。

| 函数 | 位置 | 功能 |
|------|------|------|
| `boot()` | ~L784 | 启动入口：加载产品列表 → 加载最优价格 → 加载平台信息 → 设置定时器 |
| `initBothCharts()` | ~L268 | 初始化折线图和 K 线图 LightweightCharts 实例，带重入保护 |
| `loadDataForProduct(productId)` | ~L653 | 加载产品的全部数据（仅调用 loadPlatformSeries） |
| `loadPlatformSeries(productId)` | ~L614 | Fetch `/api/platform_series` → `renderLineSeries()` + 自动选首个可见平台 K 线 |
| `renderLineSeries(platformsData)` | ~L411 | 渲染折线图：清空旧 series → 逐个添加多平台折线 → 渲染图例 |
| `toggleLineVisibility(source, visible)` | ~L346 | 切换单条折线的显隐，更新 totalVisibleLineCount 和 K 线平台联动 |
| `switchKlineSource(source)` | ~L659 | 切换 K 线数据源平台 |
| `loadCandleData(source)` | ~L675 | Fetch `/api/platform_kline` → `renderCandleChart()` |
| `renderCandleChart(data)` | ~L491 | 渲染 K 线图数据 |
| `switchKType(type)` | ~L694 | 切换周K/月K/季K |
| `renderFilterPanel()` | ~L365 | 渲染"平台筛选"checkbox 面板 |
| `renderProductList()` | ~L523 | 渲染产品列表（含 children 层级展开/收起） |
| `selectProduct(productId, li)` | ~L591 | 选中产品并加载数据 |
| `loadSources()` | ~L701 | Fetch `/api/sources` → 构建平台列表 + 筛选面板 + 全选/取消全选按钮 |
| `loadBestPrices()` | ~L770 | Fetch `/api/best_price` → 重新渲染产品列表（显示最优价格） |
| `loadStatus()` | ~L747 | Fetch `/api/last_crawl` → 更新状态栏时间和连接状态 |

**前端状态变量：**
```javascript
let lineChart = null, candleChart = null;       // 图表实例
let lineSeriesMap = {};                          // {source: lineSeries} 折线 series 映射
let allSeriesData = {};                          // {source: [{time, value}]} 折线数据备份
let candleSeries = null;                         // K线 series
let currentProductId = null;                     // 当前选中产品 ID
let currentKType = 'monthly';                    // 当前 K 线周期
let currentSource = null;                        // 当前 K 线平台
let products = [];                               // 产品列表（层级结构）
let platformInfo = [];                           // [{id, name, color, icon}]
let filterChecked = {};                          // {source: true/false} 平台勾选状态
let chartsReady = false;                         // 图表是否已初始化
let bestPriceData = [];                          // 最优价格数据
let totalVisibleLineCount = 0;                   // 当前可见折线数量
let _loadingPlatformSeries = false;              // loadPlatformSeries 防并发锁
let _initChartsRunning = false;                  // initBothCharts 防重入锁
```

---

## 五、核心配置 (config.py)

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `DATABASE_PATH` | `gpu_prices.db` | SQLite 数据库路径 |
| `CRAWLER_MODE` | `"static"` | 爬虫模式（static/browser） |
| `MAX_FILL_DAYS` | 7 | 缺失数据最大向前填充天数 |
| `MIN_DAYS_FOR_CANDLE` | 1 | 月K最低有效天数 |
| `MIN_DAYS_FOR_WEEKLY_CANDLE` | 3 | 周K最低有效天数 |
| `MIN_DAYS_FOR_QUARTERLY_CANDLE` | 10 | 季K最低有效天数 |
| `SAMPLE_DATA` | `True` | 是否插入样例数据 |
| `FLASK_HOST` | `127.0.0.1` | Flask 监听地址 |
| `FLASK_PORT` | 5000 | Flask 监听端口 |
| `FLASK_DEBUG` | `False` | Flask debug 模式 |

---

## 六、已实现的监测产品和平台

### 监测产品（5 大类）
| 产品 | 分类 | 子型号 |
|------|------|--------|
| RTX 4060 Ti | 显卡 | 七彩虹 RTX 4060 Ti Ultra W, 华硕 RTX 4060 Ti Dual |
| i5-13600KF | CPU | 盒装, 散片 |
| 金士顿 DDR4 16G 3200 | 内存 | — |
| 三星 980 PRO 1TB | SSD | — |
| 航嘉 WD650K | 电源 | — |

### 已接入平台（17 个，但仅 3 个有爬虫占位实现）
**有 parser 实现（占位返回 None）：** 京东(jd)、拼多多(pdd)、闲鱼(xianyu)
**无 parser 但保留接口：** 淘宝、苏宁易购、国美在线、亚马逊中国、抖音电商、快手电商、转转、什么值得买、慢慢买、分期乐、拍拍、微星官方商城、华硕官方商城、京东国际

---

## 七、已修复的 Bug 和当前待办

### ✅ 已修复的 Bug

| # | Bug | 修复提交 | 修复内容 |
|---|-----|---------|---------|
| 1 | `totalVisibleLineCount is not defined` | `07af485` + `f138924` | 在 IIFE 顶部声明 `let totalVisibleLineCount = 0`，toggle 中加 typeof 守卫和 min 0 边界检查 |
| 2 | `loadPlatformSeries` 无限循环刷屏 | `07af485` + `f138924` | 添加 `_loadingPlatformSeries` guard 防止并发；`_lwCheck` setInterval 在 chartsReady 后立即 clear；`initBothCharts` 添加 `_initChartsRunning` + `chartsReady` 双保险防止重入 |
| 3 | 季K time 包含 "Q" 字符 | `6075794` | `_format_time_key` 中转为 `YYYY-MM-DD`（季度第一天日期） |
| 4 | 前端状态指示缺失 | `6075794` | 添加 debugLog 和调试面板 |

### 🐞 当前遗留问题

| 优先级 | 问题 | 说明 |
|--------|------|------|
| 低 | 爬虫 parser 均为占位实现 | `_parse_xianyu`/`_parse_jd`/`_parse_pdd` 均返回 None，无真实数据采集能力。目前依赖 SAMPLE_DATA=True 生成的样例数据运行 |
| 低 | 无自动化测试 | 仅有 `check_self.py` 集成测试，无单元测试 |
| 低 | 移动端适配不完善 | 有汉堡菜单但图表在小屏上体验差 |
| 低 | 无数据导出功能 | 无法导出 CSV/Excel 报告 |
| 低 | 产品管理无 UI | 添加/删除产品需修改 config.py |

---

## 八、下一步开发建议

### P0 - 爬虫实现（最紧迫）
- 实现京东、闲鱼、拼多多的真实价格解析（`_PARSER_FUNCTIONS`）
- 添加反爬策略（Cookie 管理、代理轮换）
- 验证爬虫数据入库流程

### P1 - 功能增强
- 价格预警：设定阈值，价格跌破时推送通知
- 历史价格导出（CSV/Excel）
- 产品搜索/筛选功能
- 价格曲线缩放（选择日期范围）

### P2 - 体验优化
- 图表主题切换（暗色/亮色）
- 移动端适配优化
- 数据加载骨架屏完善
- 性能优化（时间范围选择器：1月/3月/6月/1年）

### P3 - 工程化
- 添加单元测试（`pytest`）
- Docker 部署配置
- GitHub Actions 定时爬虫
- 完善错误监控和告警

---

## 九、文件结构

```
pcwork/
├── app.py              # Flask 主应用（仅数据展示）
├── config.py           # 集中配置（产品、平台、爬虫参数、颜色方案）
├── models.py           # 数据库操作、K线聚合（约 955 行）
├── crawler.py          # 独立爬虫脚本（与 Web 解耦）
├── check_self.py       # 深度自检脚本（API/DB/文件完整性）
├── check_env.py        # 环境检查脚本
├── prompt_dev.md       # 本文件 - 项目摘要
├── requirements.txt    # Python 依赖
├── gpu_prices.db       # SQLite 数据库（样例数据）
├── static/
│   ├── style.css                        # 主样式表（GitHub Dark 主题）
│   └── lightweight-charts.standalone.production.js  # LightweightCharts 库
└── templates/
    └── index.html       # 前端单页面应用（JS 在 html 内，~855 行）
```

---

## 十、改动日志说明

每次代码变动后，运行以下命令记录日志：

**Windows:**
```batch
record_change.bat "改动描述"
```

**Linux/macOS:**
```bash
./record_change.sh "改动描述"
```

日志自动追加到 `changelog.md` 顶部。

---

## 十一、给 AI 的协作公约

AI 在处理本项目任务时，请遵守以下约定：

1. **复述确认** — AI 收到任务后，先用自己的话复述一遍任务核心逻辑，确认理解正确。
2. **分支先行** — 改代码前先创建新分支，分支名用英文体现任务（如 `feat/add-login`）。
3. **提醒记录** — 改动完成后，主动提醒用户运行 `record_change.bat "描述"` 记录日志。
4. **不合并主链** — 所有修改只在当前分支，不合并到 master，除非用户明确确认。
