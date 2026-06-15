#!/usr/bin/env bash
# record_change.sh - 追加一行时间戳日志到 changelog.md 顶部
# 用法: ./record_change.sh "改动描述"

if [ $# -lt 1 ]; then
    echo "错误：请提供改动描述，例如：./record_change.sh \"修复折线图 setData 未生效\""
    exit 1
fi

desc="$1"
timestamp=$(date "+%Y-%m-%d %H:%M")
newline="$timestamp - $desc"

# 在 changelog.md 顶部（标题行之后）插入新行
changelog="changelog.md"
tmpfile=$(mktemp)

{
    head -n 1 "$changelog" 2>/dev/null
    echo "$newline"
    tail -n +2 "$changelog" 2>/dev/null
} > "$tmpfile"

mv "$tmpfile" "$changelog"
echo "已记录"
