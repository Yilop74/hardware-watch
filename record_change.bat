@echo off
REM record_change.bat - 追加一行时间戳日志到 changelog.md 顶部
REM 用法: record_change.bat "改动描述"

if "%~1"=="" (
    echo 错误：请提供改动描述，例如：record_change.bat "修复折线图 setData 未生效"
    exit /b 1
)

setlocal enabledelayedexpansion
set "desc=%~1"

REM 获取当前日期时间（格式: YYYY-MM-DD HH:MM）
for /f "tokens=2 delims==" %%I in ('wmic os get localdatetime /value') do set dt=%%I
set "YYYY=%dt:~0,4%"
set "MM=%dt:~4,2%"
set "DD=%dt:~6,2%"
set "HH=%dt:~8,2%"
set "MIN=%dt:~10,2%"

set "timestamp=%YYYY%-%MM%-%DD% %HH%:%MIN%"
set "newline=%timestamp% - %desc%"

REM 插入新行到 changelog.md 顶部（跟在 # Changelog 标题之后）
>"%temp%\changelog_tmp.md" (
    findstr /n "^" "changelog.md" | findstr /b "1:" | findstr /v "^1:"
)

>"changelog.md" (
    for /f "usebackq delims=" %%a in ("%temp%\changelog_tmp.md") do (
        set "line=%%a"
        if "!line:~0,2!"=="1:" set "line=!line:~2!"
        echo(!line!
    )
)

(
    echo %newline%
    type "%temp%\changelog_tmp.md"
) > "changelog.md"

del "%temp%\changelog_tmp.md" 2>nul

echo 已记录
endlocal
