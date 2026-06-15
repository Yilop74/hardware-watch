"""
管道编排层 — 组装完整的数据采集流程。

流程：
  遍历 products 表所有 active 产品
  └─ 对每个产品，根据 category 确定要抓取的平台
     └─ 对每个平台，调用对应 Fetcher.fetch(keyword)
        └─ 原始价格 → Cleaner.clean() → Cleaner.determine_representative_price()
           └─ models.insert_daily_summary() 写入 price_records

特性：
- 异常隔离：单个 Fetcher 失败不影响其他 Fetcher 和其他产品
- 详细日志：控制台输出进度，文件日志记录细节
- 可直接作为独立脚本运行：python -m data_collector.pipeline
"""
import sys
import os
import logging
from datetime import date
from typing import List, Dict, Optional

# 确保项目根目录在 sys.path 中
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import config
from models import get_active_products, insert_daily_summary
from data_collector.fetchers import get_fetcher, list_available_sources
from data_collector.cleaner import Cleaner

logger = logging.getLogger("data_collector.pipeline")


def setup_pipeline_logger() -> logging.Logger:
    """配置管道日志：同时输出到控制台和按日期命名的文件。"""
    logger.setLevel(logging.DEBUG)
    logger.handlers.clear()

    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # 控制台输出 — INFO 级别
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.INFO)
    ch.setFormatter(formatter)
    logger.addHandler(ch)

    # 文件输出 — DEBUG 级别，按日期命名
    log_dir = os.path.join(os.path.dirname(__file__), "logs")
    os.makedirs(log_dir, exist_ok=True)
    today_str = date.today().isoformat()
    fh = logging.FileHandler(
        os.path.join(log_dir, f"pipeline_{today_str}.log"),
        encoding="utf-8", mode="a",
    )
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(formatter)
    logger.addHandler(fh)

    # 同时也让 fetchers 和 cleaner 的日志输出到这个 handler
    for name in ("data_collector.fetchers", "data_collector.cleaner"):
        sub_logger = logging.getLogger(name)
        sub_logger.setLevel(logging.DEBUG)
        sub_logger.handlers.clear()
        sub_logger.addHandler(ch)
        sub_logger.addHandler(fh)

    return logger


def get_enabled_fetchers(category: str) -> List[Dict]:
    """
    获取指定分类下已启用且有 Fetcher 实现的平台列表。

    从 config.DATA_SOURCES 中读取配置，与 Fetcher 注册表交叉比对。

    Returns:
        [{"source": "jd", "name": "京东", "fetcher": BaseFetcher 实例}, ...]
    """
    available = list_available_sources()
    sources = config.DATA_SOURCES.get(category, [])
    enabled = []
    for s in sources:
        parser = s.get("parser")
        if parser and parser in available:
            fetcher = get_fetcher(parser)
            if fetcher:
                enabled.append({
                    "source": parser,
                    "name": s.get("name", parser),
                    "fetcher": fetcher,
                })
    return enabled


def collect_one_product(product: Dict, cleaner: Cleaner) -> int:
    """
    采集单个产品的全部已配置平台数据。

    Args:
        product: 产品字典，含 id, name, category, keyword
        cleaner: Cleaner 实例

    Returns:
        成功写入数据库的平台数
    """
    product_id = product["id"]
    name = product["name"]
    category = product["category"]
    keyword = product["keyword"]

    enabled_fetchers = get_enabled_fetchers(category)
    if not enabled_fetchers:
        logger.info(f"  [{name}] 分类 '{category}' 无已启用的 Fetcher，跳过")
        return 0

    logger.info(f"  [{name}] ({category}) 关键词='{keyword}', "
                f"启用 Fetcher: {[f['name'] for f in enabled_fetchers]}")

    today = date.today().isoformat()
    success_count = 0

    for entry in enabled_fetchers:
        source = entry["source"]
        platform_name = entry["name"]
        fetcher = entry["fetcher"]

        raw_prices: List[float] = []
        try:
            raw_prices = fetcher.fetch(keyword)
        except Exception as e:
            logger.error(f"    [{platform_name}] 抓取异常: {e}", exc_info=True)
            continue

        if not raw_prices:
            logger.warning(f"    [{platform_name}] 无有效候选价格")
            continue

        # 清洗
        cleaned = cleaner.clean(raw_prices, category=category, product_id=product_id)
        if not cleaned:
            logger.warning(f"    [{platform_name}] 清洗后无有效价格（原始 {len(raw_prices)} 个）")
            continue

        # 确定代表价格
        rep_price = cleaner.determine_representative_price(cleaned)
        if rep_price is None:
            logger.warning(f"    [{platform_name}] 无法确定代表价格")
            continue

        # 入库
        ok = insert_daily_summary(product_id, rep_price, today, source=source)
        if ok:
            success_count += 1
            logger.info(f"    [{platform_name}] ¥{rep_price} ← "
                        f"候选 {len(raw_prices)}个 / 清洗后 {len(cleaned)}个 → 写入成功")
        else:
            logger.error(f"    [{platform_name}] 写入失败")

    return success_count


def collect_one_child_product(product: Dict, cleaner: Cleaner) -> int:
    """
    采集单个子产品的所有平台数据（与主产品相同逻辑，封装为独立方法方便逻辑隔离）。

    与 collect_one_product 逻辑一致，但因为子产品可能有不同的 keyword，
    所以保持独立调用入口。
    """
    return collect_one_product(product, cleaner)


def run_collection() -> int:
    """
    完整采集流程入口。

    遍历 products 表所有活跃产品（含子产品），逐个采集。

    Returns:
        成功写入的平台总数
    """
    logger.info("=" * 60)
    logger.info("数据采集管道启动")
    logger.info(f"日期: {date.today().isoformat()}")
    logger.info(f"注册的 Fetcher: {list_available_sources()}")
    logger.info("=" * 60)

    products = get_active_products()
    if not products:
        logger.warning("无活跃产品，跳过采集")
        return 0

    cleaner = Cleaner()
    total_success = 0

    for product in products:
        # 采集父产品
        n = collect_one_product(product, cleaner)
        total_success += n

        # 采集子产品
        children = product.get("children", [])
        for child in children:
            # child 字典来自 get_active_products()，含 id/name/category/keyword
            cn = collect_one_child_product(child, cleaner)
            total_success += cn

    logger.info("=" * 60)
    logger.info(f"采集完成: 共写入 {total_success} 个平台-产品组合")
    logger.info("=" * 60)
    return total_success


# ============================================================
#  独立运行入口
# ============================================================

def main():
    """可直接执行：python -m data_collector.pipeline"""
    setup_pipeline_logger()
    try:
        sys.exit(run_collection())
    except Exception as e:
        logger.critical(f"管道崩溃: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
