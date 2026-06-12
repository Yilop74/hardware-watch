@echo off
chcp 65001 >nul
REM ============================================
REM  装机配件价格看板 - 一键配置脚本 (Windows)
REM ============================================

setlocal enabledelayedexpansion

echo ============================================
echo   装机配件价格看板 - 一键配置
echo ============================================

REM 获取当前目录
set "SCRIPT_DIR=%CD%"
cd /d "%SCRIPT_DIR%"

REM 1. 检查项目目录
if not exist "config.py" (
    echo [ERROR] 请先在 pcwork 目录下运行此脚本
    pause
    exit /b 1
)
echo [OK] 项目目录: %SCRIPT_DIR%

REM 2. 检查 Python
where python >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo [ERROR] 未找到 python，请先安装 Python 3.8+
    pause
    exit /b 1
)

for /f "tokens=*" %%i in ('python --version 2^>^&1') do set "PY_VER=%%i"
echo [OK] Python: %PY_VER%

REM 3. 运行环境检查
echo.
echo ^>^>^> 运行环境检查...
python check_env.py

REM 4. 安装依赖
echo.
set /p INSTALL_DEPS="^>^>^> 是否安装/更新依赖? (y/n): "
if /i "!INSTALL_DEPS!"=="y" (
    echo 安装依赖...
    pip install -r requirements.txt
    echo [OK] 依赖安装完成
)

REM 5. 下载 lightweight-charts
echo.
set "LW_FILE=static\lightweight-charts.standalone.production.js"
if not exist "%LW_FILE%" (
    echo ^>^>^> 下载 lightweight-charts 库...
    if not exist "static" mkdir static
    curl -sL "https://unpkg.com/lightweight-charts@4.1.3/dist/lightweight-charts.standalone.production.js" -o "%LW_FILE%"
    if %ERRORLEVEL% equ 0 (
        echo [OK] lightweight-charts 下载完成
    ) else (
        echo [WARN] lightweight-charts 下载失败，请手动下载到 static\ 目录
    )
) else (
    echo [OK] lightweight-charts 已存在
)

REM 6. 初始化数据库
echo.
echo ^>^>^> 初始化数据库...
python -c "from models import init_db; init_db(); print('[OK] 数据库初始化完成（含样例数据）')"

REM 7. 提示
echo.
echo ============================================
echo   配置完成！
echo ============================================
echo.
echo 可选操作:
echo   1. 运行爬虫:     python crawler.py
echo   2. 启动 Web:     python app.py
echo      访问:        http://127.0.0.1:5000
echo.

REM 8. 启动 Web
set /p START_WEB="^>^>^> 是否立即启动 Web 服务? (y/n): "
if /i "!START_WEB!"=="y" (
    echo 启动 Web 服务...
    start "" python app.py
    timeout /t 3 /nobreak >nul
    echo [OK] Web 服务已启动: http://127.0.0.1:5000
    start http://127.0.0.1:5000
)

REM 9. 定时任务（Windows 使用 schtasks）
echo.
set /p INSTALL_TASK="^>^>^> 是否安装定时任务（每天 12:00 自动爬取）? (y/n): "
if /i "!INSTALL_TASK!"=="y" (
    set "PYTHON_PATH=python"
    set "CRON_CMD=!PYTHON_PATH! %SCRIPT_DIR%\crawler.py >> %SCRIPT_DIR%\crawler.log 2>&1"

    schtasks /create /tn "GpuPriceCrawler" /tr "!CRON_CMD!" /sc daily /st 12:00 /f
    if !ERRORLEVEL! equ 0 (
        echo [OK] 定时任务已创建（每天 12:00）
        echo   查看: schtasks /query /tn GpuPriceCrawler
    ) else (
        echo [WARN] 定时任务创建失败，请以管理员身份运行
    )
)

echo.
echo 完成！
pause
