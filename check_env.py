#!/usr/bin/env python3
"""
环境检查模块 - 验证运行环境是否满足项目要求。
运行: python check_env.py
"""
import sys
import os
import subprocess
import sqlite3
from pathlib import Path

# Windows 控制台 UTF-8 支持
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]

# 确保能找到同级模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config


class EnvChecker:
    """环境检查器，逐项验证运行环境。"""

    def __init__(self):
        self.results = []
        self.all_ok = True

    def check(self, name: str, ok: bool, detail: str = ""):
        """记录一项检查结果。"""
        status = "✅" if ok else "❌"
        self.results.append({"name": name, "ok": ok, "detail": detail})
        if not ok:
            self.all_ok = False
        print(f"  {status} {name}")
        if detail:
            print(f"     {detail}")

    def run(self) -> bool:
        """运行所有检查项。"""
        print("=" * 60)
        print("  装机配件价格看板 - 环境检查")
        print("=" * 60)

        # 1. Python 版本
        print("\n📋 基础环境:")
        py_version = sys.version_info
        py_ok = py_version.major >= 3 and py_version.minor >= 8
        self.check(
            "Python 版本 >= 3.8",
            py_ok,
            f"当前版本: {sys.version}"
        )

        # 2. pip 可用
        pip_ok = self._check_pip()
        self.check("pip 可用", pip_ok)

        # 3. SQLite 版本
        sv = sqlite3.sqlite_version_info
        sqlite_ok = sv >= (3, 24, 0)
        self.check(
            "SQLite 版本 >= 3.24.0 (支持 UPSERT)",
            sqlite_ok,
            f"当前版本: {'.'.join(map(str, sv))}"
        )

        # 4. 项目文件完整性
        print("\n📁 项目文件:")
        required_files = [
            "app.py", "crawler.py", "models.py",
            "config.py", "check_env.py",
            "templates/index.html",
            "requirements.txt",
            "static/lightweight-charts.standalone.production.js",
        ]
        all_files_ok = True
        missing_files = []
        for f in required_files:
            fpath = os.path.join(config.BASE_DIR, f)
            if not os.path.exists(fpath):
                all_files_ok = False
                missing_files.append(f)
        # lightweight-charts 是下载的，容忍缺失
        self.check(
            "项目文件完整性",
            all_files_ok,
            f"缺失: {', '.join(missing_files) if missing_files else '无'}"
        )

        # 5. 数据库文件
        print("\n🗄️  数据库:")
        db_exists = os.path.exists(config.DATABASE_PATH)
        if db_exists:
            db_size = os.path.getsize(config.DATABASE_PATH)
            self.check(
                "数据库文件存在",
                True,
                f"路径: {config.DATABASE_PATH}, 大小: {db_size:,} 字节"
            )
        else:
            self.check(
                "数据库文件存在 (首次运行会创建)",
                True,
                "数据库尚未初始化，运行 setup 或 python -c 'from models import init_db; init_db()' 创建"
            )

        # 6. 数据库可连接
        db_ok = False
        if db_exists:
            try:
                conn = sqlite3.connect(config.DATABASE_PATH)
                conn.execute("SELECT 1")
                conn.close()
                db_ok = True
            except Exception:
                db_ok = False
            self.check("数据库可连接", db_ok)

        # 7. 依赖包检查
        print("\n📦 依赖包:")
        required_packages = {
            "flask": "Flask",
            "requests": "requests",
            "bs4": "beautifulsoup4",
        }
        all_packages_ok = True
        missing_packages = []
        for import_name, pkg_name in required_packages.items():
            try:
                __import__(import_name)
            except ImportError:
                all_packages_ok = False
                missing_packages.append(pkg_name)

        self.check(
            "依赖包已安装",
            all_packages_ok,
            f"缺失: {', '.join(missing_packages) if missing_packages else '无 (pip install -r requirements.txt)'}"
        )

        # 8. Playwright 检查 (browser 模式)
        print("\n🌐 浏览器模式 (可选):")
        if config.CRAWLER_MODE == "browser":
            try:
                __import__("playwright")
                pw_ok = True
                detail = "playwright 已安装"
            except ImportError:
                pw_ok = False
                detail = "playwright 未安装 (pip install playwright && playwright install chromium)"
            self.check("Playwright 驱动", pw_ok, detail)
        else:
            self.check("Playwright 驱动 (当前为 static 模式)", True, "跳过检查")

        # 9. 配置文件检查
        print("\n⚙️  配置检查:")
        config_ok = True
        config_issues = []
        if not config.DEFAULT_PRODUCTS:
            config_ok = False
            config_issues.append("DEFAULT_PRODUCTS 为空")
        if config.MAX_FILL_DAYS < 0:
            config_ok = False
            config_issues.append("MAX_FILL_DAYS 必须 >= 0")
        if config.MIN_DAYS_FOR_CANDLE < 1:
            config_ok = False
            config_issues.append("MIN_DAYS_FOR_CANDLE 必须 >= 1")
        self.check(
            "配置文件有效",
            config_ok,
            f"问题: {', '.join(config_issues) if config_issues else '正常'}"
        )

        # 汇总
        print(f"\n{'=' * 60}")
        if self.all_ok:
            print("  ✅ 全部检查通过！可以启动项目。")
        else:
            print("  ⚠️  部分检查未通过，请查看上方 ❌ 项并修复。")
        print(f"{'=' * 60}")

        return self.all_ok

    @staticmethod
    def _check_pip() -> bool:
        """检查 pip 是否可用。"""
        try:
            result = subprocess.run(
                [sys.executable, "-m", "pip", "--version"],
                capture_output=True, text=True, timeout=10
            )
            return result.returncode == 0
        except Exception:
            return False


def main():
    checker = EnvChecker()
    ok = checker.run()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
