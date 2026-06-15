"""
价格清洗模块 — 独立于 Fetcher，专注数据质量。

清洗职责：
1. 去除非数字字符（货币符号、空格等）。
2. 按分类价格范围过滤异常值。
3. 与历史均值对比，过滤偏离过大的异常点。
4. 从候选列表中确定最终代表价格。

Pipeline 流程中，Fetcher 返回原始候选价格 → Cleaner 清洗 → 写入入库。
"""
import logging
import statistics
from typing import List, Optional

import config

logger = logging.getLogger(__name__)


class Cleaner:
    """
    价格清洗器。支持按分类配置价格范围、动态均值偏差检测。

    用法：
        cleaner = Cleaner()
        prices = cleaner.clean(raw_prices, category="显卡", product_id=1)
    """

    def __init__(self):
        self.price_ranges = getattr(config, "PRICE_RANGES", {})
        self.mean_deviation = getattr(config, "PRICE_MEAN_DEVIATION", 0.50)

    def clean(self, raw_prices: List[float], category: str = "",
              product_id: Optional[int] = None) -> List[float]:
        """
        清洗价格列表。

        Args:
            raw_prices: Fetcher 返回的原始价格列表
            category: 产品分类（用于范围校验）
            product_id: 产品 ID（用于历史均值校验，可选）

        Returns:
            清洗后的有效价格列表（可能为空）
        """
        if not raw_prices:
            return []

        # Step 1: 基本过滤——<=0 的去掉
        cleaned = [p for p in raw_prices if p and p > 0]

        # Step 2: 分类价格范围过滤
        cleaned = self._filter_by_range(cleaned, category)

        if not cleaned:
            return []

        # Step 3: 历史均值偏差检测（可选）
        if product_id is not None:
            cleaned = self._filter_by_mean_deviation(cleaned, product_id)

        return cleaned

    def determine_representative_price(self, cleaned_prices: List[float]) -> Optional[float]:
        """
        从清洗后的候选列表中确定代表价格。

        策略：
        - 1 个价格 → 直接使用
        - 2-3 个 → 取均值
        - 4+ 个 → 取中位数（抗异常值干扰）

        Returns:
            代表价格，None 表示无有效数据
        """
        if not cleaned_prices:
            return None

        n = len(cleaned_prices)
        if n == 1:
            return cleaned_prices[0]
        elif n <= 3:
            return round(sum(cleaned_prices) / n, 2)
        else:
            return round(statistics.median(cleaned_prices), 2)

    # ---- 内部方法 ----

    def _filter_by_range(self, prices: List[float], category: str) -> List[float]:
        """按分类价格范围过滤。"""
        range_min, range_max = self.price_ranges.get(category, (0, 999_999))
        valid = [p for p in prices if range_min <= p <= range_max]
        removed = len(prices) - len(valid)
        if removed > 0:
            logger.info(f"[Cleaner] 范围校验 {category}[{range_min},{range_max}]: "
                        f"移除 {removed}/{len(prices)} 个异常价格")
        return valid

    def _filter_by_mean_deviation(self, prices: List[float],
                                  product_id: int) -> List[float]:
        """与历史均值对比，过滤偏离过大的价格。"""
        mean_price = self._get_product_mean(product_id)
        if mean_price is None or mean_price <= 0:
            return prices  # 无历史数据时跳过

        valid = []
        for p in prices:
            deviation = abs(p - mean_price) / mean_price
            if deviation <= self.mean_deviation:
                valid.append(p)
            else:
                logger.info(f"[Cleaner] 价格 {p} 偏离历史均值 {mean_price:.2f} "
                            f"达 {deviation*100:.1f}%，已过滤")

        return valid

    @staticmethod
    def _get_product_mean(product_id: int) -> Optional[float]:
        """获取产品历史均价。"""
        from models import get_connection
        conn = get_connection()
        try:
            row = conn.execute(
                "SELECT AVG(price) as mean_price FROM price_records "
                "WHERE product_id = ? AND price IS NOT NULL AND source NOT IN ('fill', 'sample')",
                (product_id,)
            ).fetchone()
            return round(row["mean_price"], 2) if row and row["mean_price"] else None
        except Exception as e:
            logger.warning(f"[Cleaner] 查询均值失败 product_id={product_id}: {e}")
            return None
        finally:
            conn.close()
