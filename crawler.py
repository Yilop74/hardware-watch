"""
独立爬虫脚本 - 与 Flask Web 服务解耦，由 cron 定时执行。
支持多平台数据采集。
运行: python crawler.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Windows 强制 UTF-8 输出
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[union-attr]

import logging
import time
import random
import atexit
import signal
from datetime import date, datetime
from typing import Optional, Dict, Any

import requests

import config
from models import get_connection, get_active_products, insert_daily_summary, get_product_mean_price


# ---------- 日志配置 ----------
def setup_logger() -> logging.Logger:
    """配置爬虫日志：同时输出到文件和控制台。"""
    logger = logging.getLogger("crawler")
    logger.setLevel(logging.DEBUG)
    logger.handlers.clear()

    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    fh = logging.FileHandler(config.CRAWLER_LOG, encoding="utf-8", mode="a")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(formatter)
    logger.addHandler(fh)

    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.INFO)
    ch.setFormatter(formatter)
    logger.addHandler(ch)

    return logger


logger = setup_logger()


# ---------- 文件锁 ----------
_LOCK_OWNED = False


def acquire_lock() -> bool:
    """获取文件锁，防止多个爬虫实例同时运行。"""
    global _LOCK_OWNED
    lock_path = config.LOCK_FILE

    try:
        if os.path.exists(lock_path):
            with open(lock_path, "r") as f:
                content = f.read().strip()
            if content:
                try:
                    old_pid = int(content)
                    os.kill(old_pid, 0)
                    logger.warning(f"爬虫已在运行 (PID={old_pid})，退出")
                    return False
                except (OSError, ProcessLookupError):
                    logger.info(f"发现过期锁 (PID={content})，清理中...")
                    _remove_lock(lock_path)
                except ValueError:
                    logger.warning(f"锁文件内容异常: {content}，清理中...")
                    _remove_lock(lock_path)

        with open(lock_path, "w") as f:
            f.write(str(os.getpid()))
        _LOCK_OWNED = True
        logger.info(f"获取锁成功 (PID={os.getpid()})")
        return True

    except Exception as e:
        logger.error(f"获取锁失败: {e}")
        return False


def _remove_lock(lock_path: str) -> None:
    """删除锁文件。"""
    try:
        if os.path.exists(lock_path):
            os.remove(lock_path)
    except Exception as e:
        logger.warning(f"删除锁文件失败: {e}")


def release_lock() -> None:
    """释放文件锁。"""
    global _LOCK_OWNED
    if _LOCK_OWNED:
        _remove_lock(config.LOCK_FILE)
        _LOCK_OWNED = False
        logger.debug("锁已释放")


atexit.register(release_lock)


def _signal_handler(signum, frame):
    """信号处理：退出时释放锁。"""
    logger.info(f"收到信号 {signum}，退出中...")
    release_lock()
    sys.exit(0)


signal.signal(signal.SIGINT, _signal_handler)
signal.signal(signal.SIGTERM, _signal_handler)


# ---------- 价格清洗 ----------
def clean_price(price_str: str, category: str, product_mean: Optional[float] = None) -> Optional[float]:
    """清洗价格字符串。"""
    if not price_str or not price_str.strip():
        return None

    try:
        cleaned = price_str.strip()
        cleaned = cleaned.replace("¥", "").replace("￥", "").replace("$", "")
        cleaned = cleaned.replace(",", "").replace(" ", "").replace("元", "")
        price = float(cleaned)
    except (ValueError, TypeError):
        return None

    if price <= 0:
        return None

    range_min, range_max = config.PRICE_RANGES.get(category, (0, 999999))
    if price < range_min or price > range_max:
        logger.warning(f"价格 {price} 超出 {category} 范围 [{range_min}, {range_max}]")
        return None

    if product_mean is not None and product_mean > 0:
        deviation = abs(price - product_mean) / product_mean
        if deviation > config.PRICE_MEAN_DEVIATION:
            logger.warning(
                f"价格 {price} 偏离均值 {product_mean:.2f} 超过 {config.PRICE_MEAN_DEVIATION*100:.0f}%"
            )
            return None

    return round(price, 2)


def get_product_mean_price(product_id: int) -> Optional[float]:
    """获取产品历史均价（用于动态偏差检测）。"""
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT AVG(price) as mean_price FROM price_records "
            "WHERE product_id = ? AND price IS NOT NULL AND source NOT IN ('fill', 'sample')",
            (product_id,)
        ).fetchone()
        if row and row["mean_price"] is not None:
            return round(row["mean_price"], 2)
        return None
    except Exception as e:
        logger.warning(f"查询产品均值失败 product_id={product_id}: {e}")
        return None
    finally:
        conn.close()


# ---------- 平台爬取函数 ----------
# 各解析器的价格提取函数映射
_PARSER_FUNCTIONS: Dict[str, callable] = {}


def register_parser(parser_name: str):
    """装饰器：注册解析器函数。"""
    def decorator(func):
        _PARSER_FUNCTIONS[parser_name] = func
        return func
    return decorator


@register_parser("xianyu")
def _parse_xianyu(soup, category: str, mean: Optional[float]) -> Optional[float]:
    """
    闲鱼页面价格提取。
    占位实现：返回 None 表示未实现真实解析。
    """
    # logger.warning("闲鱼解析器占位未实现")
    return None


@register_parser("jd")
def _parse_jd(soup, category: str, mean: Optional[float]) -> Optional[float]:
    """京东页面价格提取。占位实现。"""
    return None


@register_parser("pdd")
def _parse_pdd(soup, category: str, mean: Optional[float]) -> Optional[float]:
    """拼多多页面价格提取。占位实现。"""
    return None


# ---------- 静态模式单平台爬取 ----------
def crawl_platform_page(keyword: str, category: str, product_id: int,
                        platform_name: str, url_template: str, parser: str) -> Optional[float]:
    """
    使用 requests 爬取单个平台的搜索页面并提取价格。

    Args:
        keyword: 搜索关键词
        category: 产品分类
        product_id: 产品 ID
        platform_name: 平台显示名
        url_template: URL 模板，含 {keyword} 占位符
        parser: 解析器标识

    Returns:
        价格浮点数，失败返回 None
    """
    # 延迟
    delay = random.uniform(config.REQUEST_DELAY_MIN, config.REQUEST_DELAY_MAX)
    time.sleep(delay)

    # 构建搜索 URL
    import urllib.parse
    quoted_keyword = urllib.parse.quote(keyword)
    search_url = url_template.replace("{keyword}", quoted_keyword)

    headers = {"User-Agent": random.choice(config.USER_AGENTS)}
    logger.info(f"  [{platform_name}] 请求: {search_url}")

    try:
        resp = requests.get(
            search_url,
            headers=headers,
            timeout=config.REQUEST_TIMEOUT,
        )
        resp.raise_for_status()

        # 尝试解析
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(resp.text, "html.parser")

        parser_func = _PARSER_FUNCTIONS.get(parser)
        if parser_func:
            mean_price = get_product_mean_price(product_id)
            price = parser_func(soup, category, mean_price)
            if price is not None:
                logger.info(f"  [{platform_name}] 价格: ¥{price}")
                return price

        logger.warning(f"  [{platform_name}] 解析器未返回有效价格（parser={parser}）")
        return None

    except requests.RequestException as e:
        logger.warning(f"  [{platform_name}] 请求失败: {e}")
        return None
    except Exception as e:
        logger.warning(f"  [{platform_name}] 解析异常: {e}")
        return None


# ---------- Browser 模式单平台爬取 ----------
def crawl_platform_browser(keyword: str, category: str, product_id: int,
                            platform_name: str, url_template: str, parser: str) -> Optional[float]:
    """使用 Playwright 爬取单个平台（备用模式）。占位实现。"""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        logger.warning(f"  [{platform_name}] Playwright 未安装")
        return None

    delay = random.uniform(config.REQUEST_DELAY_MIN, config.REQUEST_DELAY_MAX)
    time.sleep(delay)

    import urllib.parse
    quoted_keyword = urllib.parse.quote(keyword)
    search_url = url_template.replace("{keyword}", quoted_keyword)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(user_agent=random.choice(config.USER_AGENTS))
            page.goto(search_url, timeout=config.REQUEST_TIMEOUT * 1000)
            page.wait_for_timeout(3000)

            # 占位：未实现具体解析
            logger.info(f"  [{platform_name}] Browser 占位（仅打开页面）")
            browser.close()
            return None
    except Exception as e:
        logger.warning(f"  [{platform_name}] Browser 异常: {e}")
        return None


# ---------- 爬取产品（多平台） ----------
def crawl_product_all_platforms(product: dict) -> int:
    """
    爬取单个产品的所有配置平台。

    Args:
        product: 产品字典，含 id, name, category, keyword

    Returns:
        成功写入的平台数
    """
    product_id = product["id"]
    name = product["name"]
    category = product["category"]
    keyword = product["keyword"]

    logger.info(f"开始爬取 [{name}] ({category}) 关键词={keyword}")

    # 查找该分类配置的平台
    platforms = config.DATA_SOURCES.get(category, [])
    if not platforms:
        logger.warning(f"  [{name}] 分类 '{category}' 未配置数据源，跳过")
        return 0

    today = date.today().isoformat()
    success_count = 0

    for plat in platforms:
        platform_name = plat.get("name", "未知")
        url_template = plat.get("url", "")
        parser = plat.get("parser", None)

        # 跳过 parser 为 null 的平台（未实现爬虫）
        if parser is None:
            logger.info(f"  [{name}/{platform_name}] 暂无爬虫实现，已跳过")
            continue

        try:
            if config.CRAWLER_MODE == "browser":
                price = crawl_platform_browser(
                    keyword, category, product_id, platform_name, url_template, parser
                )
            else:
                price = crawl_platform_page(
                    keyword, category, product_id, platform_name, url_template, parser
                )

            if price is None or price <= 0:
                logger.warning(f"  [{name}/{platform_name}] 无有效价格")
                continue

            source_id = parser if parser else "crawl"
            ok = insert_daily_summary(product_id, price, today, source=source_id)
            if ok:
                success_count += 1
                logger.info(f"  [{name}/{platform_name}] ¥{price} → 写入成功")
            else:
                logger.error(f"  [{name}/{platform_name}] 写入失败")

        except Exception as e:
            logger.error(f"  [{name}/{platform_name}] 异常: {e}", exc_info=True)
            continue

    if success_count == 0:
        logger.info(f"  [{name}] 所有平台均无有效价格")

    return success_count


# ---------- 主入口 ----------
def run() -> int:
    """主爬虫入口。"""
    logger.info("=" * 60)
    logger.info("爬虫启动")
    logger.info(f"模式: {config.CRAWLER_MODE}")
    logger.info(f"数据库: {config.DATABASE_PATH}")
    logger.info(f"锁文件: {config.LOCK_FILE}")
    logger.info("=" * 60)

    if not acquire_lock():
        return 1

    products = get_active_products()
    if not products:
        logger.warning("无活跃产品，跳过爬取")
        return 0

    total_platforms = 0
    for product in products:
        n = crawl_product_all_platforms(product)
        total_platforms += n

    # 统计启用平台数
    platform_set = set()
    for cat, sources in config.DATA_SOURCES.items():
        for s in sources:
            platform_set.add(s.get("name", ""))

    logger.info(f"爬取完成: 共写入 {total_platforms} 个平台-产品组合")
    logger.info(f"已接入平台: {', '.join(sorted(platform_set))}")
    logger.info("=" * 60)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(run())
    except Exception as e:
        logger.critical(f"爬虫崩溃: {e}", exc_info=True)
        sys.exit(1)
