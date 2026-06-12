"""
Flask 主应用 - 只做数据展示，不集成爬虫，不集成 APScheduler。
启动: python app.py
"""
import sys
import os

# Windows 强制 UTF-8 输出
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[union-attr]

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import logging
import time
import hashlib
from datetime import datetime

from flask import Flask, jsonify, render_template, request, make_response

import config
from models import (
    get_active_products,
    get_last_crawl_info,
    get_weekly_k,
    get_monthly_k,
    get_quarterly_k,
    get_best_prices,
    get_daily_detail,
    get_distinct_sources,
    get_platform_series,
    get_platform_kline,
)

# ---------- 日志配置 ----------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.FileHandler(config.APP_LOG, encoding="utf-8", mode="a"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)

# ---------- Flask 应用 ----------
app = Flask(__name__)

# ---------- 内存缓存 ----------
_cache: dict = {}
_cache_ttl: dict = {}


def _cache_get(key: str):
    expiry = _cache_ttl.get(key)
    if expiry is None or time.time() > expiry:
        _cache.pop(key, None)
        _cache_ttl.pop(key, None)
        return None
    return _cache.get(key)


def _cache_set(key: str, value, ttl_seconds: int):
    _cache[key] = value
    _cache_ttl[key] = time.time() + ttl_seconds


def _make_cache_key(*args, **kwargs) -> str:
    raw = str(args) + str(sorted(kwargs.items()))
    return hashlib.md5(raw.encode()).hexdigest()


# ---------- 路由 ----------
@app.route("/")
def index():
    """主页面 - 返回 K 线看板页面。"""
    return render_template("index.html")


@app.route("/api/products")
def api_products():
    """
    返回产品列表 JSON。
    GET /api/products
    浏览器缓存 1 小时。
    """
    try:
        products = get_active_products()
        resp = make_response(jsonify({"code": 0, "data": products}))
        resp.headers["Cache-Control"] = "public, max-age=3600"
        return resp
    except Exception as e:
        logger.error(f"获取产品列表失败: {e}")
        return jsonify({"code": 1, "message": "获取产品列表失败"}), 500


@app.route("/api/kdata")
def api_kdata():
    """
    返回 K 线数据 JSON。
    GET /api/kdata?product_id=1&type=monthly&limit=12

    Args:
        product_id: 产品 ID
        type: "weekly" / "monthly" / "quarterly"
        limit: 可选，返回最近 N 根蜡烛
    """
    try:
        product_id = request.args.get("product_id", type=int)
        ktype = request.args.get("type", "monthly")
        limit = request.args.get("limit", type=int, default=None)

        if not product_id:
            return jsonify({"code": 1, "message": "缺少 product_id 参数"}), 400

        cache_key = _make_cache_key("kdata", product_id, ktype, limit)
        cached = _cache_get(cache_key)
        if cached is not None:
            return jsonify({"code": 0, "data": cached})

        if ktype == "weekly":
            data = get_weekly_k(product_id)
        elif ktype == "quarterly":
            data = get_quarterly_k(product_id)
        else:
            data = get_monthly_k(product_id)

        if limit is not None and limit > 0 and len(data) > limit:
            data = data[-limit:]

        _cache_set(cache_key, data, ttl_seconds=900)
        return jsonify({"code": 0, "data": data})
    except Exception as e:
        logger.error(f"获取 K 线数据失败: {e}")
        return jsonify({"code": 1, "message": "获取 K 线数据失败"}), 500


@app.route("/api/last_crawl")
def api_last_crawl():
    """返回最近一次抓取时间和来源。"""
    try:
        info = get_last_crawl_info()
        return jsonify({"code": 0, "data": info})
    except Exception as e:
        logger.error(f"获取最近抓取信息失败: {e}")
        return jsonify({"code": 1, "message": "获取最近抓取信息失败"}), 500


@app.route("/api/best_price")
def api_best_price():
    """
    返回每个产品最新一天的最低价及平台来源。
    GET /api/best_price
    """
    try:
        data = get_best_prices()
        cache_key = _make_cache_key("best_price")
        cached = _cache_get(cache_key)
        if cached is not None:
            return jsonify({"code": 0, "data": cached})
        _cache_set(cache_key, data, ttl_seconds=300)
        return jsonify({"code": 0, "data": data})
    except Exception as e:
        logger.error(f"获取最优价格失败: {e}")
        return jsonify({"code": 1, "message": "获取最优价格失败"}), 500


@app.route("/api/daily_detail")
def api_daily_detail():
    """
    返回某产品某天的各平台价格明细。
    GET /api/daily_detail?product_id=1&date=2026-06-01
    """
    try:
        product_id = request.args.get("product_id", type=int)
        target_date = request.args.get("date", type=str)
        if not product_id or not target_date:
            return jsonify({"code": 1, "message": "缺少 product_id 或 date 参数"}), 400
        data = get_daily_detail(product_id, target_date)
        return jsonify({"code": 0, "data": data})
    except Exception as e:
        logger.error(f"获取日线明细失败: {e}")
        return jsonify({"code": 1, "message": "获取日线明细失败"}), 500


@app.route("/api/sources")
def api_sources():
    """
    返回所有已配置平台列表（含颜色和图标）。
    同时标注每个平台是否有数据。
    GET /api/sources
    """
    try:
        # 获取数据中存在的平台
        active_sources = set(get_distinct_sources())
        # 获取所有已配置的平台（从 PLATFORM_COLORS 中取）
        all_configured = set()
        for s in config.PLATFORM_COLORS:
            # 排除系统来源
            if s not in ('crawl', 'sample', 'manual', 'fill'):
                all_configured.add(s)

        # 合并不重复
        all_ids = all_configured | active_sources

        platform_list = []
        for s in sorted(all_ids):
            platform_list.append({
                "id": s,
                "name": config.PLATFORM_NAMES.get(s, s),
                "color": config.PLATFORM_COLORS.get(s, "#58a6ff"),
                "icon": config.PLATFORM_ICONS.get(s, ""),
                "has_data": s in active_sources,
            })
        return jsonify({"code": 0, "data": platform_list})
    except Exception as e:
        logger.error(f"获取数据来源失败: {e}")
        return jsonify({"code": 1, "message": "获取数据来源失败"}), 500


@app.route("/api/platform_series")
def api_platform_series():
    """
    返回某产品每个平台的收盘价序列。
    GET /api/platform_series?product_id=1&days=90
    """
    try:
        product_id = request.args.get("product_id", type=int)
        days = request.args.get("days", type=int, default=None)
        if not product_id:
            return jsonify({"code": 1, "message": "缺少 product_id 参数"}), 400
        data = get_platform_series(product_id, days=days)
        return jsonify({"code": 0, "data": {"platforms": data}})
    except Exception as e:
        logger.error(f"获取平台序列失败: {e}")
        return jsonify({"code": 1, "message": "获取平台序列失败"}), 500


@app.route("/api/platform_kline")
def api_platform_kline():
    """
    返回指定平台、指定周期的 K 线数据。
    GET /api/platform_kline?product_id=1&source=jd&type=weekly
    """
    try:
        product_id = request.args.get("product_id", type=int)
        source = request.args.get("source", type=str)
        ktype = request.args.get("type", "weekly")

        if not product_id or not source:
            return jsonify({"code": 1, "message": "缺少 product_id 或 source 参数"}), 400

        cache_key = _make_cache_key("platform_kline", product_id, source, ktype)
        cached = _cache_get(cache_key)
        if cached is not None:
            return jsonify({"code": 0, "data": cached})

        data = get_platform_kline(product_id, source, ktype)
        _cache_set(cache_key, data, ttl_seconds=900)
        return jsonify({"code": 0, "data": data})
    except Exception as e:
        logger.error(f"获取平台 K 线失败: {e}")
        return jsonify({"code": 1, "message": "获取平台 K 线失败"}), 500


# ---------- 全局异常处理 ----------
@app.errorhandler(404)
def not_found(e):
    return jsonify({"code": 404, "message": "Not Found"}), 404


@app.errorhandler(500)
def server_error(e):
    logger.error(f"服务器内部错误: {e}")
    return jsonify({"code": 500, "message": "Internal Server Error"}), 500


# ---------- 启动 ----------
if __name__ == "__main__":
    try:
        logger.info(f"启动 Web 服务: http://{config.FLASK_HOST}:{config.FLASK_PORT}")
        logger.info(f"数据库: {config.DATABASE_PATH}")
        app.run(
            host=config.FLASK_HOST,
            port=config.FLASK_PORT,
            debug=config.FLASK_DEBUG,
        )
    except Exception as e:
        logger.critical(f"应用启动失败: {e}", exc_info=True)
        sys.exit(1)
