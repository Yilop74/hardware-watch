"""
数据库操作模块 - 使用 SQLite，支持 UPSERT、多平台数据和多周期 K 线聚合。
"""
import sys
import os

# Windows 强制 UTF-8 输出
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[union-attr]

import sqlite3
import logging
from datetime import datetime, timedelta, date
from typing import Optional, Dict, List, Any, Union, Tuple

import config

logger = logging.getLogger(__name__)


def get_connection() -> sqlite3.Connection:
    """获取数据库连接，启用 WAL 模式和外键约束。"""
    conn = sqlite3.connect(config.DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def init_db() -> None:
    """
    初始化数据库：自动建表，从 config.DEFAULT_PRODUCTS 初始化产品。
    若 SAMPLE_DATA=True，插入样例数据。
    """
    conn = get_connection()
    try:
        conn.executescript("""
            PRAGMA foreign_keys=OFF;

            CREATE TABLE IF NOT EXISTS products (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                name        TEXT NOT NULL,
                category    TEXT NOT NULL,
                keyword     TEXT NOT NULL,
                is_active   INTEGER NOT NULL DEFAULT 1,
                created_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                UNIQUE(name, category)
            );

            CREATE TABLE IF NOT EXISTS price_records (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id  INTEGER NOT NULL,
                price       REAL,
                source      TEXT NOT NULL DEFAULT 'crawl',
                crawl_date  TEXT NOT NULL,
                created_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (product_id) REFERENCES products(id)
            );

            PRAGMA foreign_keys=ON;
        """)

        # 尝试添加 parent_id 列（若不存在）
        try:
            conn.execute("ALTER TABLE products ADD COLUMN parent_id INTEGER DEFAULT NULL")
            logger.info("已添加 parent_id 列到 products 表")
        except sqlite3.OperationalError:
            pass  # 列已存在

        # 尝试迁移旧表索引：删除旧 UNIQUE，创建三字段联合唯一索引
        _migrate_to_multi_source(conn)

        # 初始化默认产品（支持嵌套 children）
        def _insert_product(prod, parent_id=None):
            conn.execute(
                "INSERT OR IGNORE INTO products (name, category, keyword, parent_id) VALUES (?, ?, ?, ?)",
                (prod["name"], prod["category"], prod["keyword"], parent_id)
            )
            row = conn.execute("SELECT id FROM products WHERE name=? AND category=?", (prod["name"], prod["category"])).fetchone()
            inserted_id = row["id"] if row else None
            children = prod.get("children", [])
            if children and inserted_id:
                for child in children:
                    _insert_product(child, parent_id=inserted_id)

        for prod in config.DEFAULT_PRODUCTS:
            _insert_product(prod)

        conn.commit()
        logger.info("数据库初始化完成")

        # 是否插入样例数据
        if config.SAMPLE_DATA:
            inserted = insert_sample_data(conn)
            if inserted:
                conn.commit()
                logger.info(f"已插入 {inserted} 条样例数据")
            else:
                logger.info("样例数据已存在，跳过")

    except Exception as e:
        conn.rollback()
        logger.error(f"数据库初始化失败: {e}")
        raise
    finally:
        conn.close()


def _migrate_to_multi_source(conn: sqlite3.Connection) -> None:
    """
    迁移旧表结构到多平台：
    - 移除旧的 UNIQUE(product_id, crawl_date) 索引
    - 创建新的复合唯一索引 (product_id, crawl_date, source)
    """
    try:
        # 获取现有索引信息
        cursor = conn.execute("PRAGMA index_list('price_records')")
        existing = [r for r in cursor.fetchall() if r[0] != 0]  # exclude auto-index
        has_new = any('product_crawl_source' in str(r) for r in existing)
        if has_new:
            return  # 已是最新结构

        # 尝试删除旧唯一索引
        old_name = None
        for r in existing:
            if r[1]:  # unique flag
                idx_name = r[2]
                idx_info = conn.execute(f"PRAGMA index_info('{idx_name}')").fetchall()
                cols = [c[2] for c in idx_info]
                if set(cols) == {'product_id', 'crawl_date'}:
                    old_name = idx_name
                    break

        if old_name:
            conn.execute(f"DROP INDEX IF EXISTS \"{old_name}\"")

        # 创建新索引
        conn.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS idx_price_records_product_date_source
                ON price_records(product_id, crawl_date, source)
        """)
        logger.info("已迁移到多平台索引结构")

    except Exception as e:
        logger.warning(f"索引迁移失败（可能已是新结构）: {e}")


def insert_sample_data(conn: Optional[sqlite3.Connection] = None) -> int:
    """
    为每个产品插入过去 30 天的示例价格数据，覆盖全部已配置平台。
    不同平台的价格有合理差异：闲鱼/转转偏低，京东/苏宁中等，拼多多波动大，淘宝偏高。
    返回插入的记录数，如果已有数据则返回 0。
    """
    own_conn = False
    if conn is None:
        conn = get_connection()
        own_conn = True

    try:
        # 检查是否已有任何真实或样例数据
        existing = conn.execute(
            "SELECT COUNT(*) FROM price_records"
        ).fetchone()[0]
        if existing > 0:
            logger.info("检测到已有数据记录，跳过样例数据插入")
            return 0

        products = conn.execute("SELECT id, name, category FROM products WHERE is_active = 1").fetchall()
        if not products:
            logger.warning("无活跃产品，跳过样例数据插入")
            return 0

        # 使用所有已配置平台
        platforms = config.SAMPLE_PLATFORMS
        today = date.today()
        count = 0
        import random

        # 平台价格系数：基价 × (1 + coefficient)
        # 闲鱼/转转偏低 (-), 拼多多波动大, 京东中等, 淘宝偏高 (+)
        price_coeff = {
            "xianyu": -0.08,
            "zhuanzhuan": -0.06,
            "pdd": -0.04,
            "jd": 0.00,
            "taobao": 0.05,
            "suning": 0.02,
            "gome": -0.02,
            "amazon": 0.08,
            "douyin": -0.03,
            "kuaishou": -0.02,
            "smzdm": -0.05,
            "manmanbuy": -0.03,
            "fenqile": 0.06,
            "paipai": -0.07,
            "msi_store": 0.03,
            "asus_store": 0.04,
            "jd_global": 0.10,
        }

        for prod in products:
            base_price = _get_base_price(prod["category"])
            prod_id = prod["id"]
            for i in range(30, 0, -1):
                d = today - timedelta(days=i)
                for platform in platforms:
                    random.seed(f"{prod_id}_{d.isoformat()}_{platform}")
                    coeff = price_coeff.get(platform, 0.0)
                    # 每日波动 ±3% 叠加平台偏移
                    daily_noise = random.uniform(-0.03, 0.03)
                    total_offset = coeff + daily_noise
                    price = round(base_price * (1 + total_offset), 2)
                    if price <= 0:
                        price = round(base_price * 0.5, 2)
                    try:
                        conn.execute(
                            """INSERT INTO price_records (product_id, price, source, crawl_date)
                               VALUES (?, ?, ?, ?)""",
                            (prod_id, price, platform, d.isoformat())
                        )
                        count += 1
                    except sqlite3.IntegrityError:
                        pass

        logger.info(f"样例数据插入完成，共 {count} 条（{len(platforms)} 个平台）")
        return count

    except Exception as e:
        logger.error(f"插入样例数据失败: {e}")
        return 0
    finally:
        if own_conn:
            conn.close()


def _get_base_price(category: str) -> float:
    """根据分类获取基础价格（用于样例数据生成）。"""
    mapping = {
        "显卡": 2999,
        "CPU": 1999,
        "内存": 259,
        "SSD": 899,
        "电源": 399,
    }
    return mapping.get(category, 500)


def clear_sample_data() -> int:
    """删除所有 source='sample' 的记录。返回删除的记录数。"""
    conn = get_connection()
    try:
        result = conn.execute("DELETE FROM price_records WHERE source = 'sample'")
        deleted = result.rowcount
        conn.commit()
        logger.info(f"已清除 {deleted} 条样例数据")
        return deleted
    except Exception as e:
        conn.rollback()
        logger.error(f"清除样例数据失败: {e}")
        return 0
    finally:
        conn.close()


def insert_daily_summary(product_id: int, price: float, crawl_date: Optional[str] = None,
                          source: str = 'crawl') -> bool:
    """
    UPSERT 写入单平台日线价格记录。
    使用复合唯一键 (product_id, crawl_date, source)。

    Args:
        product_id: 产品 ID
        price: 当日价格
        crawl_date: 日期字符串 %Y-%m-%d，默认为今天
        source: 数据来源平台标识

    Returns:
        是否成功
    """
    if crawl_date is None:
        crawl_date = date.today().isoformat()

    conn = get_connection()
    try:
        conn.execute(
            """INSERT INTO price_records (product_id, price, source, crawl_date)
               VALUES (?, ?, ?, ?)
               ON CONFLICT(product_id, crawl_date, source) DO UPDATE SET
                   price = COALESCE(EXCLUDED.price, price_records.price),
                   created_at = datetime('now', 'localtime')
               WHERE EXCLUDED.price IS NOT NULL""",
            (product_id, price, source, crawl_date)
        )
        conn.commit()
        return True
    except Exception as e:
        conn.rollback()
        logger.error(f"写入日线记录失败 product_id={product_id}, date={crawl_date}, source={source}: {e}")
        return False
    finally:
        conn.close()


def get_active_products() -> List[Dict[str, Any]]:
    """
    获取所有活跃产品列表（层级结构）。
    顶层产品 (parent_id IS NULL) 包含 children 属性。
    """
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT id, name, category, keyword, parent_id FROM products WHERE is_active = 1 ORDER BY parent_id NULLS FIRST, id"
        ).fetchall()

        top_level = []
        children_map: Dict[int, List[Dict]] = {}

        for r in rows:
            d = dict(r)
            pid = d["parent_id"]
            if pid is None:
                d["children"] = []
                top_level.append(d)
            else:
                if pid not in children_map:
                    children_map[pid] = []
                children_map[pid].append(d)

        # 关联 children
        for parent in top_level:
            parent["children"] = children_map.get(parent["id"], [])
            # 删除父级的 parent_id 字段
            del parent["parent_id"]
            # 也删除子级的 parent_id
            for ch in parent["children"]:
                del ch["parent_id"]

        return top_level
    except Exception as e:
        logger.error(f"查询产品列表失败: {e}")
        return []
    finally:
        conn.close()


def get_last_crawl_info() -> Dict[str, Any]:
    """查询最近一条价格记录的创建时间和来源。"""
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT created_at, source FROM price_records ORDER BY created_at DESC LIMIT 1"
        ).fetchone()
        if row:
            return {"time": row["created_at"], "source": row["source"]}
        return {"time": None, "source": None}
    except Exception as e:
        logger.error(f"查询最近抓取时间失败: {e}")
        return {"time": None, "source": None}
    finally:
        conn.close()


def get_distinct_sources() -> List[str]:
    """
    查询数据中所有不重复的平台来源（去重）。
    排除 'fill', 'sample' 等非真实来源。
    """
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT DISTINCT source FROM price_records WHERE source NOT IN ('fill', 'sample') ORDER BY source"
        ).fetchall()
        return [r["source"] for r in rows]
    except Exception as e:
        logger.warning(f"查询平台来源失败: {e}")
        return []
    finally:
        conn.close()


# ====================================================================
#  多平台当日明细
# ====================================================================

def get_daily_detail(product_id: int, target_date: str) -> List[Dict[str, Any]]:
    """
    获取指定产品某一天各平台的价格明细。

    Returns:
        [{"source": "xianyu", "price": 2150.00, "source_name": "闲鱼"}, ...]
    """
    conn = get_connection()
    try:
        rows = conn.execute(
            """SELECT source, price FROM price_records
               WHERE product_id = ? AND crawl_date = ? AND price IS NOT NULL
               ORDER BY price ASC""",
            (product_id, target_date)
        ).fetchall()
        result = []
        for r in rows:
            s = r["source"]
            result.append({
                "source": s,
                "price": r["price"],
                "source_name": config.PLATFORM_NAMES.get(s, s),
            })
        return result
    except Exception as e:
        logger.error(f"查询日线明细失败 product_id={product_id}, date={target_date}: {e}")
        return []
    finally:
        conn.close()


def get_best_prices() -> List[Dict[str, Any]]:
    """
    查询每个产品最新一天各平台的最低价及来源。

    Returns:
        [{"product_id": 1, "price": 2150.0, "source": "jd",
          "source_name": "京东", "crawl_date": "2026-06-11"}, ...]
    """
    conn = get_connection()
    try:
        # 先找到每个产品的最新有数据日期
        latest_dates = conn.execute(
            """SELECT product_id, MAX(crawl_date) as max_date
               FROM price_records WHERE price IS NOT NULL
               GROUP BY product_id"""
        ).fetchall()

        result = []
        for ld in latest_dates:
            pid = ld["product_id"]
            max_date = ld["max_date"]

            # 查找该日所有平台价格，取最低
            rows = conn.execute(
                """SELECT source, price, crawl_date FROM price_records
                   WHERE product_id = ? AND crawl_date = ? AND price IS NOT NULL
                   ORDER BY price ASC LIMIT 1""",
                (pid, max_date)
            ).fetchone()
            if rows:
                s = rows["source"]
                result.append({
                    "product_id": pid,
                    "price": rows["price"],
                    "source": s,
                    "source_name": config.PLATFORM_NAMES.get(s, s),
                    "crawl_date": rows["crawl_date"],
                })
        return result
    except Exception as e:
        logger.error(f"查询最优价格失败: {e}")
        return []
    finally:
        conn.close()


def get_platform_series(product_id: int, days: Optional[int] = None) -> List[Dict[str, Any]]:
    """
    获取每个平台该产品的每日收盘价序列。

    Args:
        product_id: 产品 ID
        days: 可选，限制返回最近 N 天数据

    Returns:
        [{"source": "xianyu", "source_name": "闲鱼",
          "series": [{"time": "2026-06-01", "value": 2150}, ...]}, ...]
    """
    conn = get_connection()
    try:
        if days is not None and days > 0:
            cutoff = (date.today() - timedelta(days=days)).isoformat()
            rows = conn.execute(
                """SELECT source, crawl_date, price FROM price_records
                   WHERE product_id = ? AND price IS NOT NULL AND crawl_date >= ?
                   ORDER BY source, crawl_date ASC""",
                (product_id, cutoff)
            ).fetchall()
        else:
            rows = conn.execute(
                """SELECT source, crawl_date, price FROM price_records
                   WHERE product_id = ? AND price IS NOT NULL
                   ORDER BY source, crawl_date ASC""",
                (product_id,)
            ).fetchall()

        platform_map: Dict[str, list] = {}
        for r in rows:
            s = r["source"]
            if s not in platform_map:
                platform_map[s] = []
            platform_map[s].append({
                "time": r["crawl_date"],
                "value": r["price"],
            })

        result = []
        for source_key, series in platform_map.items():
            result.append({
                "source": source_key,
                "source_name": config.PLATFORM_NAMES.get(source_key, source_key),
                "series": series,
            })

        result.sort(key=lambda x: x["source"])
        return result
    except Exception as e:
        logger.error(f"查询平台序列失败 product_id={product_id}: {e}")
        return []
    finally:
        conn.close()


# ====================================================================
#  多平台日线聚合：以各平台最低 close 为当日代表
# ====================================================================

def fetch_kdata(product_id: int, start_date: str, end_date: str) -> Dict[str, Dict[str, Any]]:
    """
    返回指定时间范围的多平台聚合日线数据。

    聚合逻辑：
    - 对每一天，取各平台最低的 price 作为当日 close
    - open 取当日首条记录中提供最低 close 平台的 open（即同平台首价）
    - high 取当日所有平台最高价
    - low 取当日所有平台最低价
    - source 标记为 "min_agg"（表示聚合结果）

    Returns:
        {date_str: {"open": float, "high": float, "low": float, "close": float,
                     "source": str, "source_count": int}, ...}
    """
    conn = get_connection()
    try:
        rows = conn.execute(
            """SELECT crawl_date, price, source, created_at
               FROM price_records
               WHERE product_id = ? AND crawl_date BETWEEN ? AND ?
               AND price IS NOT NULL
               ORDER BY crawl_date ASC, price ASC""",
            (product_id, start_date, end_date)
        ).fetchall()

        # 按日期分组收集所有平台价格
        daily_prices: Dict[str, List[Dict]] = {}
        for r in rows:
            d = r["crawl_date"]
            if d not in daily_prices:
                daily_prices[d] = []
            daily_prices[d].append({
                "price": r["price"],
                "source": r["source"],
            })

        result: Dict[str, Dict[str, Any]] = {}
        for d, prices in daily_prices.items():
            all_prices = [p["price"] for p in prices]
            # low = 所有平台最低价，high = 最高
            low_price = min(all_prices)
            high_price = max(all_prices)
            # close = 最低价所在平台的 close(即最低价)
            lowest_entry = prices[0]  # 已按 price ASC 排序
            close_price = lowest_entry["price"]
            source = lowest_entry["source"]
            # open 取当日各平台记录中的第一个价格（最早创建的平台首条）
            # 简单近似：取当日第一条记录的 price
            open_price = all_prices[0]

            result[d] = {
                "open": open_price,
                "high": high_price,
                "low": low_price,
                "close": close_price,
                "source": "min_agg",
                "source_count": len(prices),
                "platforms": [p["source"] for p in prices],
            }

        return result
    except Exception as e:
        logger.error(f"查询 K 线数据失败 product_id={product_id}: {e}")
        return {}
    finally:
        conn.close()


def fill_missing(records: Dict[str, Dict[str, Any]], target_date: Union[str, date]) -> Optional[Dict[str, Any]]:
    """
    向前查找最近的有效记录填充缺失日期。
    超过 MAX_FILL_DAYS 返回 None。

    Args:
        records: fetch_kdata 返回的完整日线字典（key=date str）
        target_date: 目标日期

    Returns:
        {date: target_date_str, data: {open, high, low, close, source}}
        或 None 表示无法填充
    """
    if isinstance(target_date, date):
        target_date = target_date.isoformat()

    if target_date in records and records[target_date].get("close") is not None:
        return {"date": target_date, "data": dict(records[target_date])}

    target_dt = datetime.strptime(target_date, "%Y-%m-%d").date()
    filled_price: Optional[float] = None
    filled_data: Optional[Dict] = None

    for i in range(1, config.MAX_FILL_DAYS + 1):
        lookback_date = (target_dt - timedelta(days=i)).isoformat()
        if lookback_date in records:
            entry = records[lookback_date]
            if entry.get("close") is not None:
                filled_price = entry["close"]
                filled_data = {
                    "open": filled_price,
                    "high": filled_price,
                    "low": filled_price,
                    "close": filled_price,
                    "source": "fill",
                    "source_count": 0,
                }
                break

    if filled_price is None:
        return None

    return {"date": target_date, "data": filled_data}


# ====================================================================
#  内部工具函数
# ====================================================================

def _get_product_date_range(product_id: int) -> Optional[Tuple[str, str]]:
    """获取产品的第一条和最后一条记录日期。"""
    conn = get_connection()
    try:
        row = conn.execute(
            """SELECT MIN(crawl_date) as min_date, MAX(crawl_date) as max_date
               FROM price_records WHERE product_id = ?""",
            (product_id,)
        ).fetchone()
        if row and row["min_date"] and row["max_date"]:
            return (row["min_date"], row["max_date"])
        return None
    except Exception as e:
        logger.error(f"查询产品日期范围失败 product_id={product_id}: {e}")
        return None
    finally:
        conn.close()


def _group_by_period(all_entries: List[Optional[dict]], period: str) -> Dict[str, List[dict]]:
    """
    按周期分组。

    Args:
        all_entries: 完整日线序列（含填充）
        period: 'weekly' / 'monthly' / 'quarterly'

    Returns:
        {period_key: [{date, data}, ...], ...}

    Note:
        weekly 的 period_key 格式为 "2026-W23|2026-05-11"（周一日期附在 | 后），
        供后续生成 time 时间戳用。
    """
    from datetime import date as dt_date

    groups: Dict[str, List[dict]] = {}
    for entry in all_entries:
        if entry is None:
            continue
        d = entry["date"]
        dt = datetime.strptime(d, "%Y-%m-%d")
        if period == "weekly":
            # ISO 周：key 格式 "2026-W23|2026-05-11"（周一日期）
            iso_year, iso_week, _ = dt.isocalendar()
            # 计算该周周一日期
            monday = dt - timedelta(days=dt.weekday())
            key = f"{iso_year}-W{iso_week:02d}|{monday.strftime('%Y-%m-%d')}"
        elif period == "monthly":
            key = f"{dt.year}-{dt.month:02d}"
        elif period == "quarterly":
            q = (dt.month - 1) // 3 + 1
            key = f"{dt.year}-Q{q}"
        else:
            key = d
        groups.setdefault(key, []).append(entry)

    sorted_groups = sorted(groups.items(), key=lambda x: x[0])
    return dict(sorted_groups)


def _count_original_valid_days(records: Dict[str, Dict[str, Any]], group_entries: List[dict]) -> int:
    """
    统计组内原始有效天数：
    - 能从 fetch_kdata 原始记录中直接查到
    - 且 source != 'sample'
    - 且价格非 None
    """
    count = 0
    for entry in group_entries:
        if entry is None:
            continue
        d = entry["date"]
        if d in records:
            rec = records[d]
            if rec.get("source") != "sample" and rec.get("close") is not None:
                count += 1
    return count


def _compute_ohcl(group_entries: List[dict]) -> Dict[str, Any]:
    """基于组内所有非 None 价格计算 OHLC。"""
    valid = [e for e in group_entries if e and e.get("data") and e["data"].get("close") is not None]
    if not valid:
        return {"open": None, "high": None, "low": None, "close": None}

    prices = [e["data"]["close"] for e in valid]
    if not prices:
        return {"open": None, "high": None, "low": None, "close": None}

    first_data = valid[0]["data"]
    open_price = first_data.get("open") or first_data.get("close") or prices[0]
    close_price = valid[-1]["data"].get("close") or prices[-1]

    return {
        "open": open_price,
        "high": max(prices),
        "low": min(prices),
        "close": close_price,
    }


# ====================================================================
#  K 线聚合：_aggregate_k 通用函数，三种周期共用
# ====================================================================

def _aggregate_k(product_id: int, period: str, min_days: int) -> List[Dict[str, Any]]:
    """
    通用 K 线聚合函数。

    Args:
        product_id: 产品 ID
        period: 'weekly' / 'monthly' / 'quarterly'
        min_days: 该周期最小有效天数阈值

    Returns:
        [{"time": "2026-06" / "2026-05-11", "open": x, "high": x, "low": x, "close": x}, ...]
        weekly 返回 "YYYY-MM-DD" 字符串，monthly/quarterly 返回字符串。
    """
    date_range = _get_product_date_range(product_id)
    if date_range is None:
        logger.warning(f"产品 {product_id} 无任何数据")
        return []

    start_str, end_str = date_range
    start = datetime.strptime(start_str, "%Y-%m-%d").date()
    end = datetime.strptime(end_str, "%Y-%m-%d").date()

    records = fetch_kdata(product_id, start_str, end_str)
    if not records:
        return []

    # 补全所有自然日
    all_entries: List[Optional[dict]] = []
    current = start
    while current <= end:
        entry = fill_missing(records, current)
        all_entries.append(entry)
        current += timedelta(days=1)

    groups = _group_by_period(all_entries, period)

    candles = []
    for period_key, group_entries in groups.items():
        valid_days = _count_original_valid_days(records, group_entries)
        if valid_days < min_days:
            candles.append({
                "time": _format_time_key(period_key, period),
                "open": None,
                "high": None,
                "low": None,
                "close": None,
            })
            continue
        ohcl = _compute_ohcl(group_entries)
        candles.append({"time": _format_time_key(period_key, period), **ohcl})

    return candles


def _format_time_key(period_key: str, period: str):
    """
    将 period_key 转换为图表可识别的 time 格式。
    - weekly: "2026-05-11"（该周周一，兼容 candlestickSeries）
    - monthly: "2026-06-01" 字符串（当月首日）
    - quarterly: "2026-04-01" 字符串（季度首日）
    """
    if period == "weekly":
        # key 格式 "2026-W23|2026-05-11" | 后为周一日期
        parts = period_key.split("|")
        if len(parts) == 2:
            return parts[1]  # "2026-05-11"
        return period_key
    elif period == "monthly":
        # 将 "2026-06" 转换为 "2026-06-01"（当月第一天）
        parts = period_key.split("-")
        if len(parts) == 2:
            return period_key + "-01"
        return period_key
    elif period == "quarterly":
        # 将 "2026-Q2" 转换为 "2026-04-01"
        parts = period_key.split("-Q")
        if len(parts) == 2:
            year = parts[0]
            q = parts[1]
            month_map = {"1": "01-01", "2": "04-01", "3": "07-01", "4": "10-01"}
            return year + "-" + month_map.get(q, "01-01")
        return period_key
    return period_key


def get_weekly_k(product_id: int) -> List[Dict[str, Any]]:
    """
    生成周 K 线数据（ISO 周）。
    使用 MIN_DAYS_FOR_WEEKLY_CANDLE 作为有效天数阈值。
    """
    return _aggregate_k(product_id, "weekly", config.MIN_DAYS_FOR_WEEKLY_CANDLE)


def get_monthly_k(product_id: int) -> List[Dict[str, Any]]:
    """生成月 K 线数据。"""
    return _aggregate_k(product_id, "monthly", config.MIN_DAYS_FOR_CANDLE)


def get_quarterly_k(product_id: int) -> List[Dict[str, Any]]:
    """生成季 K 线数据。"""
    return _aggregate_k(product_id, "quarterly", config.MIN_DAYS_FOR_QUARTERLY_CANDLE)


def fetch_platform_kdata(product_id: int, source: str, start_date: str, end_date: str) -> Dict[str, Dict[str, Any]]:
    """
    返回指定产品在指定平台上指定时间范围的日线记录。

    Returns:
        {date_str: {"open": float, "high": float, "low": float, "close": float,
                     "source": str, "source_count": int}, ...}
    """
    conn = get_connection()
    try:
        rows = conn.execute(
            """SELECT crawl_date, price, created_at FROM price_records
               WHERE product_id = ? AND source = ? AND crawl_date BETWEEN ? AND ?
               AND price IS NOT NULL
               ORDER BY crawl_date ASC""",
            (product_id, source, start_date, end_date)
        ).fetchall()

        result: Dict[str, Dict[str, Any]] = {}
        for r in rows:
            d = r["crawl_date"]
            p = r["price"]
            if d not in result:
                result[d] = {"open": p, "high": p, "low": p, "close": p, "source": source, "source_count": 1}
            else:
                entry = result[d]
                entry["high"] = max(entry["high"], p)
                entry["low"] = min(entry["low"], p)
                entry["close"] = p
                entry["source_count"] += 1

        return result
    except Exception as e:
        logger.error(f"查询平台 K 线数据失败 product_id={product_id}, source={source}: {e}")
        return {}
    finally:
        conn.close()


def _aggregate_k_by_source(product_id: int, source: str, period: str, min_days: int) -> List[Dict[str, Any]]:
    """
    基于单平台的日线数据聚合 K 线（用于平台级 K 线）。

    Args:
        product_id: 产品 ID
        source: 平台标识
        period: 'weekly' / 'monthly' / 'quarterly'
        min_days: 该周期最小有效天数阈值

    Returns:
        [{"time": x, "open": x, ...}]
    """
    date_range = _get_product_date_range(product_id)
    if date_range is None:
        return []

    start_str, end_str = date_range
    start = datetime.strptime(start_str, "%Y-%m-%d").date()
    end = datetime.strptime(end_str, "%Y-%m-%d").date()

    records = fetch_platform_kdata(product_id, source, start_str, end_str)
    if not records:
        return []

    all_entries: List[Optional[dict]] = []
    current = start
    while current <= end:
        entry = fill_missing(records, current)
        all_entries.append(entry)
        current += timedelta(days=1)

    groups = _group_by_period(all_entries, period)

    candles = []
    for period_key, group_entries in groups.items():
        valid_days = _count_original_valid_days(records, group_entries)
        if valid_days < min_days:
            candles.append({
                "time": _format_time_key(period_key, period),
                "open": None, "high": None, "low": None, "close": None,
            })
            continue
        ohcl = _compute_ohcl(group_entries)
        candles.append({"time": _format_time_key(period_key, period), **ohcl})

    return candles


def get_platform_kline(product_id: int, source: str, ktype: str = "weekly") -> List[Dict[str, Any]]:
    """
    获取指定平台指定周期的 K 线数据。

    Args:
        product_id: 产品 ID
        source: 平台标识，如 'jd'
        ktype: 'weekly' / 'monthly' / 'quarterly'

    Returns:
        [{"time": x, "open": x, "high": x, "low": x, "close": x}, ...]
    """
    if ktype == "weekly":
        min_days = config.MIN_DAYS_FOR_WEEKLY_CANDLE
    elif ktype == "quarterly":
        min_days = config.MIN_DAYS_FOR_QUARTERLY_CANDLE
    else:
        min_days = config.MIN_DAYS_FOR_CANDLE

    return _aggregate_k_by_source(product_id, source, ktype, min_days)
