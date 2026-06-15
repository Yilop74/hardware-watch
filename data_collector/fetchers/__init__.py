"""
Fetcher 注册表 — 统一管理所有平台的 Fetcher 实现。

外部通过 get_fetcher(source) 获取 Fetcher 实例，无需关心具体实现类。

每个新增的 Fetcher 只需在 fetchers/ 目录下创建文件 + 在下面注册即可。
"""
import logging
from typing import Dict, Optional, Type

from .base import BaseFetcher

logger = logging.getLogger(__name__)

# ============================================================
#  注册表：source 标识 → Fetcher 类
#  新增平台只需在此追加一行
# ============================================================
_FETCHER_CLASSES: Dict[str, Type[BaseFetcher]] = {}


def register(source: str):
    """装饰器：将 Fetcher 类注册到全局注册表。"""
    def decorator(cls):
        if not issubclass(cls, BaseFetcher):
            raise TypeError(f"{cls.__name__} 必须继承 BaseFetcher")
        cls.source = source  # 自动设置 source
        _FETCHER_CLASSES[source] = cls
        logger.debug(f"[FetcherRegistry] 已注册: {source} → {cls.__name__}")
        return cls
    return decorator


def get_fetcher(source: str, **kwargs) -> Optional[BaseFetcher]:
    """
    获取指定平台的 Fetcher 实例。

    Args:
        source: 平台标识，如 "jd", "xianyu"
        **kwargs: 传递给 Fetcher 构造函数的参数

    Returns:
        BaseFetcher 实例，无对应实现时返回 None
    """
    cls = _FETCHER_CLASSES.get(source)
    if cls is None:
        logger.warning(f"[FetcherRegistry] 平台 '{source}' 无已注册的 Fetcher 实现")
        return None
    try:
        return cls(**kwargs)
    except Exception as e:
        logger.error(f"[FetcherRegistry] 实例化 {source} Fetcher 失败: {e}")
        return None


def list_available_sources() -> list:
    """返回所有已注册的平台标识列表。"""
    return list(_FETCHER_CLASSES.keys())


# ============================================================
#  导入具体实现（触发 register 装饰器，自动注册）
# ============================================================
from . import jd_fetcher        # noqa: F401, E402 — 触发注册
from . import xianyu_fetcher    # noqa: F401, E402
