# 🖥️ 装机配件价格看板

个人本地运行的硬件配件价格监控和 K 线看板工具。长期无人值守运行。

## 功能

- 📊 产品价格 K 线展示（周K/月K/季K）
- 🤖 多平台定时自动爬取价格（每个产品可配置多个数据源）
- 🔒 爬虫防重复锁、异常吞噬、日志完备
- 🗃️ SQLite 存储，三字段复合唯一索引 UPSERT 写入
- 🧹 价格清洗（范围校验、动态均值偏差检测）
- 📈 TradingView Lightweight Charts 本地化 K 线图
- 🌐 多平台价格对比：支持闲鱼、京东、拼多多等
- 💰 全网最低价汇总：每日取各平台最低价生成 K 线
- ⚠️ 数据不足时蜡烛留空，不填假数据

## 快速开始

### 方式一：一键配置（推荐）

**Linux/macOS:**
```bash
chmod +x setup.sh && ./setup.sh
```

**Windows:**
```batch
双击 setup.bat
```

### 方式二：手动配置

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 下载 lightweight-charts
mkdir -p static
curl -sL "https://unpkg.com/lightweight-charts@4.1.3/dist/lightweight-charts.standalone.production.js" \
    -o "static/lightweight-charts.standalone.production.js"

# 3. 初始化数据库（含样例数据）
python -c "from models import init_db; init_db()"

# 4. 启动服务
python app.py
```

访问 http://127.0.0.1:5000

## 项目结构

```
pcwork/
├── app.py              # Flask Web 服务
├── crawler.py          # 独立爬虫脚本
├── models.py           # 数据库操作
├── config.py           # 集中配置
├── check_env.py        # 环境检查器
├── setup.sh            # Linux/macOS 一键配置
├── setup.bat           # Windows 一键配置
├── requirements.txt    # Python 依赖
├── templates/
│   └── index.html      # 前端看板
├── static/
│   └── lightweight-charts.standalone.production.js  # 本地化 K 线库
├── crawler.log         # 爬虫运行日志
├── app.log             # Web 服务日志
└── README.md           # 本文件
```

## 配置定时任务

### Linux/macOS (crontab)
```bash
# 每天 12:00 执行爬虫
(crontab -l 2>/dev/null; echo "0 12 * * * cd /path/to/pcwork && /usr/bin/python3 crawler.py >> /path/to/pcwork/crawler.log 2>&1") | crontab -
```

### Windows (任务计划程序)
```batch
schtasks /create /tn "GpuPriceCrawler" /tr "python C:\path\to\pcwork\crawler.py" /sc daily /st 12:00
```

## 添加新产品

编辑 `config.py` 中的 `DEFAULT_PRODUCTS` 列表：

```python
DEFAULT_PRODUCTS = [
    {"name": "七彩虹 RTX 4060 Ti", "category": "显卡", "keyword": "RTX 4060 Ti"},
    # 在此添加：
    {"name": "新产品名", "category": "分类", "keyword": "搜索关键词"},
]
```

添加后运行：
```bash
python -c "from models import init_db; init_db()"
```

## 爬虫实现说明

当前 `crawler.py` 中的 `crawl_static()` 和 `crawl_browser()` 为**占位实现**。要使用真实数据：

1. **Static 模式**（默认）：编辑 `crawler.py` 的 `crawl_static()` 函数，配置目标网站 URL 和解析逻辑
2. **Browser 模式**：取消注释 `requirements.txt` 中的 playwright 行，安装 browser 驱动，编辑 `crawl_browser()` 函数
3. **启用样例数据**：设置 `config.SAMPLE_DATA=True` 可预览 K 线效果

## 样例数据

`SAMPLE_DATA=True` 时，首次初始化会为每个产品插入 30 天模拟价格（source='sample'）。
样例数据在 K 线统计时被排除，不会影响真实数据的统计阈值。

清除样例数据：
```bash
python -c "from models import clear_sample_data; print(f'已删除 {clear_sample_data()} 条')"
```

## 环境要求

- Python >= 3.8
- SQLite >= 3.24.0（UPSERT 支持）
- pip

## 技术栈

- Python 3.8+ / Flask / SQLite
- TradingView Lightweight Charts（前端本地化）
- requests / BeautifulSoup（static 爬虫）
- Playwright（可选 browser 爬虫）

## 常见问题

**Q: 图表不显示？**
A: 检查是否已下载 `static/lightweight-charts.standalone.production.js`。运行 `check_env.py` 查看。

**Q: 页面空白/加载失败？**
A: 打开浏览器开发者工具 (F12)，查看 Network 标签确认 API 路由是否返回数据。

**Q: 如何切换月K/季K？**
A: 页面右上角有"月K"和"季K"按钮，点击切换。

**Q: 样例数据和真实数据冲突？**
A: 样例数据仅初始插入一次。如果已有 crawl 来源的真实数据，初始化时会跳过样例插入。

## 改动日志

每次代码变动后，请运行以下命令记录改动日志：

**Windows:**
```batch
record_change.bat "改动描述"
```

**Linux/macOS:**
```bash
./record_change.sh "改动描述"
```

日志自动追加到 `changelog.md` 顶部，格式为 `YYYY-MM-DD HH:MM - 改动描述`。
