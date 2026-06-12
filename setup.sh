#!/usr/bin/env bash
#
# 一键配置脚本（Linux/macOS）
# 使用: chmod +x setup.sh && ./setup.sh
#
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo "============================================"
echo "  装机配件价格看板 - 一键配置"
echo "============================================"

# 1. 检查项目目录（应在 pcwork 目录下）
if [ ! -f "config.py" ]; then
    echo "[ERROR] 请先在 pcwork 目录下运行此脚本"
    exit 1
fi
echo "[OK] 项目目录: $(pwd)"

# 2. 检查 Python 可用
if ! command -v python3 &>/dev/null; then
    echo "[ERROR] 未找到 python3"
    exit 1
fi
echo "[OK] Python: $(python3 --version)"

# 3. 运行环境检查
echo ""
echo ">>> 运行环境检查..."
python3 check_env.py || true

# 4. 安装依赖
echo ""
read -p ">>> 是否安装/更新依赖? (y/n): " INSTALL_DEPS
if [ "$INSTALL_DEPS" = "y" ] || [ "$INSTALL_DEPS" = "Y" ]; then
    echo "安装依赖..."
    pip install -r requirements.txt
    echo "[OK] 依赖安装完成"
fi

# 5. 下载 lightweight-charts
echo ""
LW_FILE="static/lightweight-charts.standalone.production.js"
if [ ! -f "$LW_FILE" ]; then
    echo ">>> 下载 lightweight-charts 库..."
    mkdir -p static
    curl -sL "https://unpkg.com/lightweight-charts@4.1.3/dist/lightweight-charts.standalone.production.js" \
        -o "$LW_FILE"
    echo "[OK] lightweight-charts 下载完成"
else
    echo "[OK] lightweight-charts 已存在"
fi

# 6. 初始化数据库
echo ""
echo ">>> 初始化数据库..."
python3 -c "
from models import init_db
init_db()
print('[OK] 数据库初始化完成（含样例数据）')
"

# 7. 提示
echo ""
echo "============================================"
echo "  配置完成！"
echo "============================================"
echo ""
echo "可选操作:"
echo "  1. 运行爬虫获取真实数据: python3 crawler.py"
echo "  2. 启动 Web 服务:    python3 app.py"
echo "     Web 访问:         http://127.0.0.1:5000"
echo ""
echo ">>> 是否立即启动 Web 服务? (y/n): "
read -r START_WEB
if [ "$START_WEB" = "y" ] || [ "$START_WEB" = "Y" ]; then
    echo "启动 Web 服务..."
    python3 app.py &
    sleep 2
    echo "[OK] Web 服务已启动: http://127.0.0.1:5000"
fi

# 8. 定时任务
echo ""
read -p ">>> 是否安装定时任务（每天 12:00 自动爬取）? (y/n): " INSTALL_CRON
if [ "$INSTALL_CRON" = "y" ] || [ "$INSTALL_CRON" = "Y" ]; then
    PYTHON_PATH=$(command -v python3)
    CRON_JOB="0 12 * * * cd $SCRIPT_DIR && $PYTHON_PATH crawler.py >> $SCRIPT_DIR/crawler.log 2>&1"
    (crontab -l 2>/dev/null; echo "$CRON_JOB") | crontab -
    echo "[OK] 定时任务已安装（每天 12:00）"
    echo "  查看定时任务: crontab -l"
fi

echo ""
echo "完成！"
