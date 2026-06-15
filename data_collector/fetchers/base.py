"""
抽象基类 — 所有平台 Fetcher 需继承此类。
定义统一的 fetch(keyword) -> List[float] 接口。
"""
from abc import ABC, abstractmethod
from typing import List, Optional


class FetchError(Exception):
    """Fetcher 级别异常：网络错误、解析失败等。抛出后由 Pipeline 捕获并记录。"""
    pass


class BaseFetcher(ABC):
    """
    所有平台 Fetcher 的基类。

    - fetch(keyword) 接收搜索关键词，返回该产品的所有候选价格列表。
    - 返回空列表表示本次没抓到任何价格（非异常）。
    - 网络错误、反爬拦截等应抛出 FetchError。
    - Fetcher 只负责抓取，不清洗、不存库。
    """

    # 平台标识 (小写英文，与 config.PLATFORM_NAMES / price_records.source 对应)
    source: str = ""

    @abstractmethod
    def fetch(self, keyword: str) -> List[float]:
        """
        抓取指定关键词的价格列表。

        Args:
            keyword: 搜索关键词，如 "七彩虹 4060 Ti Ultra"

        Returns:
            价格浮点数列表（可能为空），如 [2499.0, 2599.0, 2699.0]

        Raises:
            FetchError: 网络错误、反爬拦截、解析失败等异常情况
        """
        ...

    def get_name(self) -> str:
        """获取平台显示名（fallback 为 source 值）。"""
        # 在导入时懒加载以避免循环引用
        try:
            import config
            return config.PLATFORM_NAMES.get(self.source, self.source)
        except ImportError:
            return self.source
