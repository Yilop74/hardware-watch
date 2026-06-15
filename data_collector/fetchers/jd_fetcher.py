"""
京东 Fetcher — 使用 Playwright 模拟浏览器搜索并提取商品价格。

京东搜索页面需要 JavaScript 渲染，因此必须使用 browser 模式。

Cookie 策略（2026-06）：
京东搜索页现在需要登录态（pt_key / pt_pin Cookie）才能访问商品列表。
- 若 config.COOKIES["jd"] 中配置了有效值 → 注入 Cookie，尝试登录态访问
- 若未配置 → 以无登录模式运行，会输出清晰日志
"""
import re
import logging
from typing import List, Optional
from playwright.sync_api import sync_playwright

from .base import BaseFetcher, FetchError
from . import register
from .cookie_utils import get_cookie_string, log_cookie_status

logger = logging.getLogger(__name__)

SEARCH_URL = "https://search.jd.com/Search?keyword={keyword}"


@register("jd")
class JDFetcher(BaseFetcher):
    """
    京东搜索页价格抓取。

    策略：
    1. 读取 Cookie 配置。若有登录态 Cookie 则注入 Playwright context。
    2. 打开搜索页，等待商品列表渲染。
    3. 从商品卡片的 ".gl-item" 中提取价格（.p-price i）。
    4. 返回所有找到的价格。
    """

    source = "jd"

    def __init__(self, headless: bool = True, timeout_ms: int = 30000):
        self.headless = headless
        self.timeout_ms = timeout_ms

    def fetch(self, keyword: str) -> List[float]:
        import urllib.parse
        quoted = urllib.parse.quote(keyword)
        url = SEARCH_URL.replace("{keyword}", quoted)

        # --- Cookie 状态 ---
        cookie_string = get_cookie_string("jd")
        if cookie_string:
            logger.info(f"[JD] 检测到京东 Cookie（{len(cookie_string)} 字符），将注入登录态")
        else:
            logger.info("[JD] 未配置京东 Cookie，将以无登录模式运行，"
                        "无法获取价格。如需采集，请在 config.py 中配置 COOKIES['jd']")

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

                # 注入 Cookie（如果有）
                if cookie_string:
                    # 京东 Cookie 通常关联 passport.jd.com 和 jd.com 域名
                    for domain in ["jd.com", ".jd.com", "passport.jd.com"]:
                        context.add_cookies([
                            {"name": pair.split("=", 1)[0],
                             "value": pair.split("=", 1)[1],
                             "domain": domain,
                             "path": "/"}
                            for pair in cookie_string.split("; ")
                            if "=" in pair
                        ])

                page = context.new_page()

                logger.info(f"[JD] 打开搜索页: {url}")
                page.goto(url, timeout=self.timeout_ms, wait_until="domcontentloaded")

                # 等待商品列表容器出现
                try:
                    page.wait_for_selector(".gl-item", timeout=15000)
                except Exception:
                    logger.warning("[JD] 商品列表容器 .gl-item 未出现（可能反爬或页面崩溃）")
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

        except Exception as e:
            raise FetchError(f"[JD] 抓取异常: {e}")

        prices = sorted(set(round(p, 2) for p in prices))
        logger.info(f"[JD] 关键词 '{keyword}' 共提取 {len(prices)} 个价格: {prices}")
        return prices

    @staticmethod
    def _parse_price_text(text: str) -> Optional[float]:
        """从价格文本字符串中解析浮点数。"""
        cleaned = re.sub(r'[^\d.]', '', text.replace(',', ''))
        try:
            val = float(cleaned)
            return val if val > 0 else None
        except (ValueError, TypeError):
            return None
