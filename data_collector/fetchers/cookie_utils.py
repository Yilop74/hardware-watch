"""
Cookie 工具 — 从 config.COOKIES 中读取平台 Cookie，构造请求头字符串。

所有 Fetcher 统一通过此模块获取 Cookie，避免重复代码。
"""
import logging
from typing import Dict, Optional

logger = logging.getLogger(__name__)


_TEMPLATE_VALUES = {"在此填入", None, ""}  # 占位/空值集合


def get_cookie_string(source: str) -> Optional[str]:
    """
    从 config.COOKIES 读取指定平台的 Cookie，拼接成 HTTP Cookie 头字符串。

    如果未配置（值为 None、空字符串或包含"在此填入"），返回 None，
    调用方应据此以无登录模式运行并给出日志提示。

    Args:
        source: 平台标识，如 "jd", "xianyu"

    Returns:
        "pt_key=xxx; pt_pin=xxx" 格式字符串，或 None
    """
    import config

    cookie_dict: Dict[str, str] = config.COOKIES.get(source, {})
    if not cookie_dict:
        return None

    # 过滤掉模板值/空值
    parts = []
    for key, val in cookie_dict.items():
        if val is None or str(val).strip() in ("",):
            continue
        if "在此填入" in str(val):
            continue
        parts.append(f"{key}={val}")

    if not parts:
        return None

    return "; ".join(parts)


def has_cookie(source: str) -> bool:
    """检查指定平台是否已配置有效 Cookie。"""
    return get_cookie_string(source) is not None


def log_cookie_status(source: str, platform_name: str) -> bool:
    """
    统一的 Cookie 状态日志输出。

    Returns:
        True 有有效 Cookie，False 无 Cookie
    """
    cstr = get_cookie_string(source)
    if cstr:
        logger.info(f"  [{platform_name}] 已配置 Cookie（{len(cstr)} 字符），将使用登录态")
        return True
    else:
        logger.info(f"  [{platform_name}] 未配置有效 Cookie，将以无登录模式运行，"
                     f"部分网站可能无法获取价格")
        return False
