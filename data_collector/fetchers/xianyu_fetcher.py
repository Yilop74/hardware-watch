"""
闲鱼 Fetcher — 使用 requests 爬取闲鱼搜索页并提取价格。

闲鱼页面主要由服务端渲染，静态请求即可获取商品列表。
若后续反爬加强，可降级到 Playwright（复用 base.py 接口无需改调用方）。
"""
import re
import logging
from typing import List, Optional

import requests
from bs4 import BeautifulSoup

from .base import BaseFetcher, FetchError
from . import register

logger = logging.getLogger(__name__)

SEARCH_URL = "https://s.2.taobao.com/list?q={keyword}"


@register("xianyu")
class XianyuFetcher(BaseFetcher):
    """
    闲鱼搜索页价格抓取。

    策略：
    1. requests 请求搜索页面。
    2. 解析 HTML 提取商品价格（.price 或类似选择器）。
    3. 返回所有候选价格列表。
    """

    source = "xianyu"

    def __init__(self, timeout: int = 30):
        self.timeout = timeout

    def fetch(self, keyword: str) -> List[float]:
        import urllib.parse
        quoted = urllib.parse.quote(keyword)
        url = SEARCH_URL.replace("{keyword}", quoted)

        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/125.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }

        logger.info(f"[闲鱼] 请求搜索页: {url}")

        try:
            resp = requests.get(url, headers=headers, timeout=self.timeout)
            resp.raise_for_status()
            # 强制 UTF-8 解码
            resp.encoding = "utf-8"
        except requests.RequestException as e:
            raise FetchError(f"[闲鱼] 请求失败: {e}")

        # 解析 HTML
        soup = BeautifulSoup(resp.text, "html.parser")
        prices = self._extract_prices(soup)

        prices = sorted(set(round(p, 2) for p in prices))
        logger.info(f"[闲鱼] 关键词 '{keyword}' 共提取 {len(prices)} 个价格: {prices}")
        return prices

    def _extract_prices(self, soup: BeautifulSoup) -> List[float]:
        """
        从 BeautifulSoup 对象中提取所有价格。

        闲鱼页面的价格可能出现在：
        - .price 元素
        - span 中包含 "¥" 的元素
        """
        prices: List[float] = []

        # 尝试多种选择器
        selectors = [
            ".price",
            ".item-price",
            '[class*="price"]',
            "span.price",
        ]

        for selector in selectors:
            elements = soup.select(selector)
            for el in elements:
                text = el.get_text(strip=True)
                price = self._parse_price_text(text)
                if price is not None:
                    prices.append(price)

        # 如果上述选择器没找到，尝试全局正则提取
        if not prices:
            page_text = soup.get_text()
            prices = self._regex_extract(page_text)

        return prices

    @staticmethod
    def _parse_price_text(text: str) -> Optional[float]:
        """从文本中解析价格。"""
        if not text:
            return None
        # 去掉货币符号和空白字符
        cleaned = re.sub(r'[^\d.]', '', text.replace(',', ''))
        try:
            val = float(cleaned)
            return val if 0 < val < 1_000_000 else None
        except (ValueError, TypeError):
            return None

    @staticmethod
    def _regex_extract(text: str) -> List[float]:
        """全局正则匹配价格模式。"""
        # 匹配 ¥ 或 ￥ 开头的数字
        pattern = r'[¥￥]\s*(\d+(?:,\d{3})*(?:\.\d{1,2})?)'
        matches = re.findall(pattern, text)
        prices = []
        for m in matches:
            cleaned = m.replace(',', '')
            try:
                val = float(cleaned)
                if 0 < val < 1_000_000:
                    prices.append(val)
            except ValueError:
                continue
        return prices
