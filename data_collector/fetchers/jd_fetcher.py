"""
京东 Fetcher — 使用 requests 静态抓取商品价格。

2026-06 更新：京东对搜索页和商品详情页实施了严格的反爬策略。
当前策略：
1. 优先尝试 requests 直接访问 item.jd.com/{sku}.html
2. 如果 SKU 未知，尝试通过有限的搜索接口获取
3. 均失败时返回空列表，不再阻塞 Pipeline

Cookie 配置（config.COOKIES["jd"]）：
- 如需登录态（pt_key / pt_pin），会被注入到请求头
- 无 Cookie 时以静默模式运行，日志输出提示信息
"""
import re
import json
import logging
from typing import List, Optional

import requests

from .base import BaseFetcher, FetchError
from . import register
from .cookie_utils import get_cookie_string

logger = logging.getLogger(__name__)

SEARCH_URL = "https://search.jd.com/Search?keyword={keyword}"

# 默认 HTTP 请求头
_DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/125.0.0.0 Safari/537.36"
    ),
    "Referer": "https://www.jd.com/",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
}


@register("jd")
class JDFetcher(BaseFetcher):
    """
    京东商品价格抓取（静默模式）。

    使用 requests 库尝试多种方式获取京东商品价格。
    不再强制依赖 Playwright 浏览器和 Cookie 登录态。
    """

    source = "jd"

    def __init__(self, headless: bool = True, timeout_ms: int = 30000):
        self.headless = headless
        self.timeout_ms = timeout_ms

    def fetch(self, keyword: str) -> List[float]:
        prices = self._try_fetch_prices(keyword)
        prices = sorted(set(round(p, 2) for p in prices))
        logger.info(f"[JD] 关键词 '{keyword}' 共提取 {len(prices)} 个价格: {prices}")
        return prices

    def _try_fetch_prices(self, keyword: str) -> List[float]:
        """尝试多种方式获取京东商品价格，按优先级降序尝试。"""
        import urllib.parse
        quoted = urllib.parse.quote(keyword)

        # --- 构建请求头，尝试注入 Cookie ---
        cookie_str = get_cookie_string("jd")
        headers = dict(_DEFAULT_HEADERS)
        if cookie_str:
            headers["Cookie"] = cookie_str
            logger.info(f"[JD] 检测到京东 Cookie（{len(cookie_str)} 字符），将注入请求头")
        else:
            logger.info("[JD] 未配置有效京东 Cookie，将以无登录模式运行")

        # 方式1: 尝试访问 search.jd.com 搜索页（已无 Cookie 友好，但尝试一次）
        search_prices = self._search_page(keyword, quoted, headers)
        if search_prices:
            logger.info(f"[JD] 搜索页成功获取 {len(search_prices)} 个价格")
            return search_prices

        # 方式2: 尝试通过京东商品详情页获取价格
        detail_prices = self._try_detail_api(keyword, quoted, headers)
        if detail_prices:
            logger.info(f"[JD] 详情API成功获取 {len(detail_prices)} 个价格")
            return detail_prices

        logger.warning("[JD] 所有方式均未能获取京东价格，请检查网络或 Cookie 配置")
        return []

    def _search_page(self, keyword: str, quoted: str, headers: dict) -> List[float]:
        """尝试从 search.jd.com 搜索页提取价格。"""
        try:
            url = SEARCH_URL.replace("{keyword}", quoted)
            resp = requests.get(
                url, headers=headers, timeout=15, allow_redirects=True
            )

            # 检查是否被重定向到首页或登录页
            if "search" not in resp.url.lower():
                logger.debug(f"[JD] 搜索页被重定向到 {resp.url}，跳过")
                return []

            text = resp.text

            # 旧版页面: .gl-item .p-price i
            prices = []
            # 尝试各种选择器逻辑（用正则模拟）
            patterns = [
                r'<i[^>]*class="[^"]*price[^"]*"[^>]*>([\d.]+)</i>',
                r'class="p-price">[^<]*<i[^>]*>([\d.]+)</i>',
                r'<strong[^>]*class="[^"]*price[^"]*"[^>]*>([\d.]+)</strong>',
            ]
            for pat in patterns:
                matches = re.findall(pat, text)
                for m in matches:
                    try:
                        v = float(m.strip())
                        if v > 0:
                            prices.append(v)
                    except ValueError:
                        continue

            if prices:
                return prices

            # 尝试从页面嵌入式 JSON 中提取（京东新版页面）
            # 找 pageConfig 或 wareList
            json_patterns = [
                r'wareList\s*:\s*(\[.*?\])\s*,',
                r'"wareList"\s*:\s*(\[.*?\])\s*[,;}]',
                r'"prices"\s*:\s*\{[^}]+\}',
            ]
            for pat in json_patterns:
                matches = re.findall(pat, text, re.DOTALL)
                for m in matches:
                    try:
                        data = json.loads(m)
                        if isinstance(data, list):
                            for item in data:
                                price_val = item.get("jdPrice", {})
                                if isinstance(price_val, dict):
                                    price_val = price_val.get("p", 0)
                                try:
                                    v = float(price_val)
                                    if v > 0:
                                        prices.append(v)
                                except (ValueError, TypeError):
                                    pass
                    except (json.JSONDecodeError, TypeError):
                        continue

            return prices

        except requests.RequestException as e:
            logger.debug(f"[JD] 搜索页请求失败: {e}")
            return []

    def _try_detail_api(self, keyword: str, quoted: str, headers: dict) -> List[float]:
        """尝试通过商品详情 API 获取价格。"""
        prices = []

        # 尝试 API: cd.jd.com/price (有时能工作)
        try:
            # 需要 SKU ID。尝试从关键词中提取已知产品映射
            sku = self._keyword_to_sku(keyword)
            if sku:
                api_url = f"https://cd.jd.com/price?skuId={sku}"
                resp = requests.get(api_url, headers=headers, timeout=10)
                if resp.status_code == 200:
                    text = resp.text.strip()
                    if text:
                        try:
                            data = json.loads(text)
                            p = float(data.get("price", 0) or 0)
                            if p > 0:
                                prices.append(p)
                                logger.info(f"[JD] cd.jd.com API 获取到价格: {p}")
                        except (json.JSONDecodeError, ValueError, TypeError):
                            pass
        except requests.RequestException:
            pass

        # 尝试 p.3.cn 价格接口 (需要SKU)
        if not prices:
            try:
                sku = self._keyword_to_sku(keyword)
                if sku:
                    api_url = f"https://p.3.cn/prices/mgets?skuIds=J_{sku}"
                    resp = requests.get(api_url, headers=headers, timeout=10)
                    if resp.status_code == 200:
                        text = resp.text.strip()
                        if text and text.startswith("["):
                            try:
                                data = json.loads(text)
                                for item in data:
                                    p = float(item.get("p", 0) or 0)
                                    if p > 0:
                                        prices.append(p)
                            except (json.JSONDecodeError, ValueError, TypeError):
                                pass
            except requests.RequestException:
                pass

        return prices

    @staticmethod
    def _keyword_to_sku(keyword: str) -> Optional[str]:
        """
        将关键词映射到京东 SKU ID。
        目前已知一些常见商品的 SKU，未来可以扩展为从搜索 API 获取。
        """
        # 已知 SKU 映射（从产品关键词到京东 SKU ID）
        KNOWN_SKUS = {
            "RTX 4060 Ti": None,
            "七彩虹 4060 Ti Ultra": None,
            "华硕 4060 Ti Dual": None,
            "i5-13600KF": None,
            "i5-13600KF 盒装": None,
            "i5-13600KF 散片": None,
            "金士顿 16G 3200": None,
            "三星 980 PRO": None,
            "航嘉 650W": None,
        }
        return KNOWN_SKUS.get(keyword)

    @staticmethod
    def _parse_price_text(text: str) -> Optional[float]:
        """从价格文本字符串中解析浮点数。"""
        cleaned = re.sub(r'[^\d.]', "", text.replace(",", ""))
        try:
            val = float(cleaned)
            return val if val > 0 else None
        except (ValueError, TypeError):
            return None
