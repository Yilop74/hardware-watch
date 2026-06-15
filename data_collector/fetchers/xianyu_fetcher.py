"""
闲鱼 Fetcher — 使用 requests 爬取闲鱼搜索页并提取价格。

闲鱼页面主要由服务端渲染，静态请求即可获取商品列表。
若后续反爬加强，可降级到 Playwright（复用 base.py 接口无需改调用方）。

Cookie 策略（2026-06）：
闲鱼搜索页现在可能需要登录态（与淘宝共用 Cookie，域名 s.2.taobao.com）。
- 若 config.COOKIES["xianyu"] 中配置了有效值 → 注入 Cookie，尝试登录态访问
- 若未配置 → 以无登录模式运行，输出清晰日志
"""
import re
import logging
from typing import List, Optional

import requests
from bs4 import BeautifulSoup

from .base import BaseFetcher, FetchError
from . import register
from .cookie_utils import get_cookie_string

logger = logging.getLogger(__name__)

SEARCH_URL = "https://s.2.taobao.com/list?q={keyword}"


@register("xianyu")
class XianyuFetcher(BaseFetcher):
    """
    闲鱼搜索页价格抓取。

    策略：
    1. 读取 Cookie 配置。若有登录态 Cookie 则注入请求头。
    2. requests 请求搜索页面。
    3. 解析 HTML 提取商品价格（.price 或类似选择器）。
    4. 返回所有候选价格列表。
    """

    source = "xianyu"

    def __init__(self, timeout: int = 30):
        self.timeout = timeout

    def fetch(self, keyword: str) -> List[float]:
        import urllib.parse
        quoted = urllib.parse.quote(keyword)
        url = SEARCH_URL.replace("{keyword}", quoted)

        cookie_string = get_cookie_string("xianyu")
        if cookie_string:
            logger.info(f"[闲鱼] 检测到闲鱼 Cookie（{len(cookie_string)} 字符），将注入登录态")
        else:
            logger.info("[闲鱼] 未配置有效 Cookie，将以无登录模式运行。"
                        "如需采集，请在 config.py 中配置 COOKIES['xianyu']")

        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/125.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }

        if cookie_string:
            headers["Cookie"] = cookie_string

        logger.info(f"[闲鱼] 请求搜索页: {url}")

        try:
            resp = requests.get(url, headers=headers, timeout=self.timeout)
            resp.raise_for_status()
            resp.encoding = "utf-8"
        except requests.RequestException as e:
            raise FetchError(f"[闲鱼] 请求失败: {e}")

        soup = BeautifulSoup(resp.text, "html.parser")
        prices = self._extract_prices(soup)

        prices = sorted(set(round(p, 2) for p in prices))
        logger.info(f"[闲鱼] 关键词 '{keyword}' 共提取 {len(prices)} 个价格: {prices}")
        return prices

    def _extract_prices(self, soup: BeautifulSoup) -> List[float]:
        prices: List[float] = []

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

        if not prices:
            page_text = soup.get_text()
            prices = self._regex_extract(page_text)

        return prices

    @staticmethod
    def _parse_price_text(text: str) -> Optional[float]:
        if not text:
            return None
        cleaned = re.sub(r'[^\d.]', '', text.replace(',', ''))
        try:
            val = float(cleaned)
            return val if 0 < val < 1_000_000 else None
        except (ValueError, TypeError):
            return None

    @staticmethod
    def _regex_extract(text: str) -> List[float]:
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
