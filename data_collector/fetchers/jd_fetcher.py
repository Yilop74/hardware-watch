"""
京东 Fetcher — 使用 Playwright 模拟浏览器搜索并提取商品价格。

京东搜索页面需要 JavaScript 渲染，因此必须使用 browser 模式。
"""
import re
import logging
from typing import List, Optional
from playwright.sync_api import sync_playwright, TimeoutError as PwTimeout

from .base import BaseFetcher, FetchError
from . import register

logger = logging.getLogger(__name__)

SEARCH_URL = "https://search.jd.com/Search?keyword={keyword}"


@register("jd")
class JDFetcher(BaseFetcher):
    """
    京东搜索页价格抓取。

    策略：
    1. 打开搜索页，等待商品列表渲染。
    2. 从商品卡片的 ".gl-item" 中提取价格（.p-price i）。
    3. 返回所有找到的价格（最多前 20 个）。
    """

    source = "jd"

    def __init__(self, headless: bool = True, timeout_ms: int = 30000):
        """
        Args:
            headless: 是否无头模式。调试时可设为 False。
            timeout_ms: 页面加载超时（毫秒）。
        """
        self.headless = headless
        self.timeout_ms = timeout_ms

    def fetch(self, keyword: str) -> List[float]:
        """
        抓取京东商品价格。

        返回多个候选价格，Pipeline 将取中位数或均值作为当日代表价格。
        """
        import urllib.parse
        quoted = urllib.parse.quote(keyword)
        url = SEARCH_URL.replace("{keyword}", quoted)

        prices: List[float] = []

        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(headless=self.headless)
                context = browser.new_context(
                    user_agent=(
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/125.0.0.0 Safari/537.36"
                    ),
                    viewport={"width": 1920, "height": 1080},
                )
                page = context.new_page()

                logger.info(f"[JD] 打开搜索页: {url}")
                page.goto(url, timeout=self.timeout_ms, wait_until="domcontentloaded")

                # 等待商品列表容器出现
                try:
                    page.wait_for_selector(".gl-item", timeout=15000)
                except PwTimeout:
                    logger.warning("[JD] 商品列表容器 .gl-item 未出现，可能被反爬")
                    browser.close()
                    return []

                # 等待价格元素渲染
                page.wait_for_timeout(3000)

                # 提取所有价格
                price_elements = page.query_selector_all(".gl-item .p-price i")
                if not price_elements:
                    logger.warning("[JD] 未找到价格元素 .p-price i，尝试备用选择器")
                    price_elements = page.query_selector_all(".gl-item .p-price")

                for el in price_elements:
                    try:
                        text = el.inner_text().strip()
                        price = self._parse_price_text(text)
                        if price is not None and price > 0:
                            prices.append(price)
                    except Exception:
                        continue

                browser.close()

        except PwTimeout as e:
            raise FetchError(f"[JD] 页面加载超时: {e}")
        except Exception as e:
            raise FetchError(f"[JD] 抓取异常: {e}")

        # 去重并排序
        prices = sorted(set(round(p, 2) for p in prices))
        logger.info(f"[JD] 关键词 '{keyword}' 共提取 {len(prices)} 个价格: {prices}")
        return prices

    @staticmethod
    def _parse_price_text(text: str) -> Optional[float]:
        """从价格文本字符串中解析浮点数。"""
        # 京东价格格式如 "¥2,599.00" 或 "2599"
        cleaned = re.sub(r'[^\d.]', '', text.replace(',', ''))
        try:
            val = float(cleaned)
            return val if val > 0 else None
        except (ValueError, TypeError):
            return None
