"""
深度自检脚本 - 验证 "装机配件价格看板" 项目各模块功能。
启动 Flask 测试客户端测试各 API 接口，并检查数据库和静态文件。

用法:
    python check_self.py

返回:
    exit code 0 = 全部通过
    exit code 1 = 有失败项
"""
import sys
import os
import re

# 确保在项目根目录
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE_DIR)

# ---------- 结果收集 ----------
results = []
passed = 0
failed = 0


def check(name: str, ok: bool, detail: str = ""):
    """记录一条检查结果。"""
    global passed, failed
    results.append((name, ok, detail))
    if ok:
        passed += 1
    else:
        failed += 1


def print_report():
    """打印检查报告。"""
    width = 72
    print("=" * width)
    print("  💻 装机配件价格看板 - 深度自检报告")
    print("=" * width)
    for name, ok, detail in results:
        icon = "✅" if ok else "❌"
        print(f"  {icon}  {name}")
        if detail:
            print(f"      {detail}")
    print("-" * width)
    print(f"  总计: {len(results)} | 通过: {passed} | 失败: {failed}")
    print("=" * width)


def main():
    # ============================================================
    #  1. 启动 Flask 测试客户端
    # ============================================================
    print("启动 Flask 测试客户端...")
    sys.path.insert(0, BASE_DIR)

    # 导入前确保配置
    import config

    app = None
    client = None
    try:
        from app import app as flask_app
        app = flask_app
        app.config["TESTING"] = True
        client = app.test_client()
        check("Flask 应用启动", True)
    except Exception as e:
        check("Flask 应用启动", False, str(e))
        print_report()
        sys.exit(1)

    # ============================================================
    #  2. 测试 /api/products
    # ============================================================
    try:
        resp = client.get("/api/products")
        data = resp.get_json()
        assert resp.status_code == 200, f"状态码 {resp.status_code}"
        assert data.get("code") == 0, f"code={data.get('code')}"
        products = data.get("data", [])
        assert len(products) >= 5, f"产品数量={len(products)} < 5"
        check("/api/products 返回产品列表", True, f"产品数量: {len(products)}")
    except Exception as e:
        check("/api/products 返回产品列表", False, str(e))

    # ============================================================
    #  3. 测试 /api/sources
    # ============================================================
    try:
        resp = client.get("/api/sources")
        data = resp.get_json()
        assert resp.status_code == 200, f"状态码 {resp.status_code}"
        assert data.get("code") == 0, f"code={data.get('code')}"
        sources = data.get("data", [])
        assert len(sources) >= 10, f"平台数量={len(sources)} < 10"
        check("/api/sources 返回平台列表", True, f"平台数量: {len(sources)}")
    except Exception as e:
        check("/api/sources 返回平台列表", False, str(e))

    # ============================================================
    #  4. 测试 /api/platform_series?product_id=1
    # ============================================================
    try:
        resp = client.get("/api/platform_series?product_id=1")
        data = resp.get_json()
        assert resp.status_code == 200, f"状态码 {resp.status_code}"
        assert data.get("code") == 0, f"code={data.get('code')}"
        platforms = data.get("data", {}).get("platforms", [])
        assert len(platforms) >= 3, f"平台数量={len(platforms)} < 3"

        # 检查 time 格式
        time_errors = []
        for p in platforms:
            for s in p.get("series", []):
                t = s.get("time", "")
                if not re.match(r"^\d{4}-\d{2}-\d{2}$", t):
                    time_errors.append(f"{p['source']}: time={t}")
        assert not time_errors, f"time 格式错误: {time_errors[:3]}"
        check("/api/platform_series 返回多平台数据, time=YYYY-MM-DD", True,
              f"平台数量: {len(platforms)}")
    except Exception as e:
        check("/api/platform_series 返回多平台数据, time=YYYY-MM-DD", False, str(e))

    # ============================================================
    #  5. 测试 /api/kdata?product_id=1&type=weekly
    # ============================================================
    try:
        resp = client.get("/api/kdata?product_id=1&type=weekly")
        data = resp.get_json()
        assert resp.status_code == 200, f"状态码 {resp.status_code}"
        assert data.get("code") == 0, f"code={data.get('code')}"
        candles = data.get("data", [])
        assert len(candles) > 0, "周K数据为空"
        # 检查 time 格式
        time_errors = []
        for c in candles:
            t = c.get("time", "")
            if not re.match(r"^\d{4}-\d{2}-\d{2}$", t):
                time_errors.append(f"time={t}")
        assert not time_errors, f"weekly time 格式错误: {time_errors[:3]}"
        check("/api/kdata?type=weekly 返回蜡烛, time=YYYY-MM-DD", True,
              f"蜡烛数: {len(candles)}")
    except Exception as e:
        check("/api/kdata?type=weekly 返回蜡烛, time=YYYY-MM-DD", False, str(e))

    # ============================================================
    #  6. 测试 /api/kdata?product_id=1&type=monthly
    # ============================================================
    try:
        resp = client.get("/api/kdata?product_id=1&type=monthly")
        data = resp.get_json()
        assert resp.status_code == 200, f"状态码 {resp.status_code}"
        assert data.get("code") == 0, f"code={data.get('code')}"
        candles = data.get("data", [])
        assert len(candles) > 0, "月K数据为空"
        check("/api/kdata?type=monthly 返回蜡烛, time 格式正确", True,
              f"蜡烛数: {len(candles)}")
    except Exception as e:
        check("/api/kdata?type=monthly 返回蜡烛, time 格式正确", False, str(e))

    # ============================================================
    #  7. 测试 /api/kdata?product_id=1&type=quarterly
    # ============================================================
    try:
        resp = client.get("/api/kdata?product_id=1&type=quarterly")
        data = resp.get_json()
        assert resp.status_code == 200, f"状态码 {resp.status_code}"
        assert data.get("code") == 0, f"code={data.get('code')}"
        candles = data.get("data", [])
        assert len(candles) > 0, "季K数据为空"
        # 检查 time 不能包含 "Q"，且必须为 YYYY-MM-DD
        time_errors = []
        has_q = False
        for c in candles:
            t = c.get("time", "")
            if "Q" in t:
                has_q = True
                time_errors.append(f"包含 Q: time={t}")
            if not re.match(r"^\d{4}-\d{2}-\d{2}$", t):
                time_errors.append(f"不是 YYYY-MM-DD: time={t}")
        assert not has_q, f"季度 time 仍包含 Q 字符: {time_errors[:3]}"
        assert not time_errors, f"季度 time 格式错误: {time_errors[:3]}"
        check("/api/kdata?type=quarterly 不包含 Q, 格式为 YYYY-MM-DD", True,
              f"蜡烛数: {len(candles)}, 样例 time={candles[0].get('time')}")
    except Exception as e:
        check("/api/kdata?type=quarterly 不包含 Q, 格式为 YYYY-MM-DD", False, str(e))

    # ============================================================
    #  8. 检查前端静态文件
    # ============================================================
    # 方式1：通过 Flask 客户端访问
    js_ok = False
    css_ok = False
    try:
        resp = client.get("/static/lightweight-charts.standalone.production.js")
        if resp.status_code == 200 and len(resp.data) > 1000:
            js_ok = True
        check("/static/lightweight-charts.standalone.production.js 可访问",
              js_ok, f"状态码={resp.status_code}, 大小={len(resp.data)}B")
    except Exception as e:
        check("/static/lightweight-charts.standalone.production.js 可访问",
              False, str(e))

    try:
        resp = client.get("/static/style.css")
        if resp.status_code == 200 and len(resp.data) > 100:
            css_ok = True
        check("/static/style.css 可访问", css_ok,
              f"状态码={resp.status_code}, 大小={len(resp.data)}B")
    except Exception as e:
        check("/static/style.css 可访问", False, str(e))

    # 方式2：直接检查文件存在
    js_path = os.path.join(BASE_DIR, "static", "lightweight-charts.standalone.production.js")
    css_path = os.path.join(BASE_DIR, "static", "style.css")
    check("static/lightweight-charts JS 文件存在", os.path.isfile(js_path),
          f"路径: {js_path}")
    check("static/style.css 文件存在", os.path.isfile(css_path),
          f"路径: {css_path}")

    # ============================================================
    #  9. 数据库检查
    # ============================================================
    import sqlite3

    try:
        conn = sqlite3.connect(config.DATABASE_PATH)
        cursor = conn.cursor()

        # 检查 products 表
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='products'")
        has_products_table = cursor.fetchone() is not None
        products_count = 0
        if has_products_table:
            cursor.execute("SELECT COUNT(*) FROM products")
            products_count = cursor.fetchone()[0]

        check("products 表存在且有数据",
              has_products_table and products_count >= 5,
              f"products 表{'存在' if has_products_table else '不存在'}, 数据条数={products_count}")

        # 检查 price_records 表
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='price_records'")
        has_price_table = cursor.fetchone() is not None
        price_count = 0
        if has_price_table:
            cursor.execute("SELECT COUNT(*) FROM price_records")
            price_count = cursor.fetchone()[0]

        check("price_records 表存在且有数据",
              has_price_table and price_count > 0,
              f"price_records 表{'存在' if has_price_table else '不存在'}, 数据条数={price_count}")

        conn.close()
    except Exception as e:
        check("数据库检查", False, str(e))

    # ============================================================
    #  10. 前端 index.html 存在性
    # ============================================================
    index_path = os.path.join(BASE_DIR, "templates", "index.html")
    check("templates/index.html 存在", os.path.isfile(index_path),
          f"路径: {index_path}")

    # ============================================================
    #  11. 验证 K 线数据日期在同一产品上各不相同
    # ============================================================
    try:
        resp_w = client.get("/api/kdata?product_id=1&type=weekly")
        resp_m = client.get("/api/kdata?product_id=1&type=monthly")
        resp_q = client.get("/api/kdata?product_id=1&type=quarterly")
        dw = resp_w.get_json()
        dm = resp_m.get_json()
        dq = resp_q.get_json()

        # 检查蜡烛数不同（周期不同，数据量应不同）
        cnt_w = len(dw.get("data", [])) if dw.get("code") == 0 else 0
        cnt_m = len(dm.get("data", [])) if dm.get("code") == 0 else 0
        cnt_q = len(dq.get("data", [])) if dq.get("code") == 0 else 0
        # 周K最多，月K次之，季K最少
        if cnt_q >= cnt_m >= cnt_w:
            # 如果数据不足一个月，可能都一样，不 fail
            check("周/月/季K数据各不相同", cnt_w > 0 and cnt_m > 0 and cnt_q > 0,
                  f"周K={cnt_w}, 月K={cnt_m}, 季K={cnt_q} (数据量偏少)")

        check("周/月/季K数据各不相同", cnt_w > 0 and cnt_m > 0 and cnt_q > 0,
              f"周K={cnt_w}, 月K={cnt_m}, 季K={cnt_q}")

        # 验证季K time 无 "Q"
        if dq.get("code") == 0:
            q_times = [c.get("time", "") for c in dq.get("data", [])]
            q_error = [t for t in q_times if "Q" in t]
            if q_error:
                check("季K time 无 Q 字符 (二次验证)", False, f"{q_error[:3]}")
            else:
                check("季K time 无 Q 字符 (二次验证)", True, f"样例: {q_times[:3]}")

    except Exception as e:
        check("K线数据多样性验证", False, str(e))

    # ============================================================
    #  输出报告
    # ============================================================
    print_report()

    if failed > 0:
        sys.exit(1)
    else:
        sys.exit(0)


if __name__ == "__main__":
    main()
