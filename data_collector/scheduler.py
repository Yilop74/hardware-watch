"""
定时调度器 — 独立进程，按固定间隔执行数据采集管道。

不依赖 Flask，不与 app.py 有任何交互。

启动方式：
  python -m data_collector.scheduler           # 默认间隔
  python -m data_collector.scheduler --interval 60   # 每 60 分钟执行一次
  python -m data_collector.scheduler --once          # 只运行一次

安全特性：
- 文件锁（复用 config.LOCK_FILE 路径），防止多个调度实例同步运行
- SIGNAL 处理（SIGINT/SIGTERM），优雅退出
"""
import sys
import os
import time
import argparse
import logging
import signal
import atexit
from datetime import datetime

# 确保项目根目录在 sys.path 中
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import config

logger = logging.getLogger("data_collector.scheduler")

# 默认调度间隔（分钟）
DEFAULT_INTERVAL_MINUTES = 60

# 文件锁
_LOCK_OWNED = False


# ---------- 文件锁（与 crawler.py 独立，使用不同锁文件） ----------

SCHEDULER_LOCK = os.path.join(config.BASE_DIR, "scheduler.lock")


def acquire_lock() -> bool:
    """获取调度器文件锁。"""
    global _LOCK_OWNED
    try:
        if os.path.exists(SCHEDULER_LOCK):
            with open(SCHEDULER_LOCK, "r") as f:
                content = f.read().strip()
            if content:
                try:
                    old_pid = int(content)
                    os.kill(old_pid, 0)
                    logger.warning(f"调度器已在运行 (PID={old_pid})，退出")
                    return False
                except (OSError, ProcessLookupError):
                    logger.info(f"发现过期锁 (PID={content})，清理中...")
                    _remove_lock()
                except ValueError:
                    logger.warning(f"锁文件内容异常: {content}，清理中...")
                    _remove_lock()

        with open(SCHEDULER_LOCK, "w") as f:
            f.write(str(os.getpid()))
        _LOCK_OWNED = True
        logger.info(f"获取锁成功 (PID={os.getpid()})")
        return True
    except Exception as e:
        logger.error(f"获取锁失败: {e}")
        return False


def _remove_lock() -> None:
    """删除锁文件。"""
    try:
        if os.path.exists(SCHEDULER_LOCK):
            os.remove(SCHEDULER_LOCK)
    except Exception as e:
        logger.warning(f"删除锁文件失败: {e}")


def release_lock() -> None:
    """释放文件锁。"""
    global _LOCK_OWNED
    if _LOCK_OWNED:
        _remove_lock()
        _LOCK_OWNED = False
        logger.debug("调度器锁已释放")


def setup_logger() -> logging.Logger:
    """配置调度器日志。"""
    logger.setLevel(logging.DEBUG)
    logger.handlers.clear()

    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.INFO)
    ch.setFormatter(formatter)
    logger.addHandler(ch)

    log_dir = os.path.join(os.path.dirname(__file__), "logs")
    os.makedirs(log_dir, exist_ok=True)
    fh = logging.FileHandler(
        os.path.join(log_dir, "scheduler.log"),
        encoding="utf-8", mode="a",
    )
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(formatter)
    logger.addHandler(fh)

    return logger


def run_scheduled(interval_minutes: int) -> None:
    """
    定时循环执行数据采集。

    Args:
        interval_minutes: 轮询间隔（分钟）
    """
    atexit.register(release_lock)

    if not acquire_lock():
        sys.exit(1)

    logger.info(f"调度器启动，采集间隔: {interval_minutes} 分钟")
    logger.info(f"按 Ctrl+C 停止")

    cycle = 0
    while True:
        cycle += 1
        logger.info("-" * 50)
        logger.info(f"第 {cycle} 轮采集开始 ({datetime.now().strftime('%H:%M:%S')})")
        logger.info("-" * 50)

        try:
            from data_collector.pipeline import run_collection, setup_pipeline_logger
            # 确保 pipeline 的日志也被配置
            setup_pipeline_logger()
            count = run_collection()
            logger.info(f"第 {cycle} 轮采集结束，共写入 {count} 条记录")
        except Exception as e:
            logger.error(f"第 {cycle} 轮采集异常: {e}", exc_info=True)

        logger.info(f"等待 {interval_minutes} 分钟后开始下一轮...")
        logger.info("=" * 50)

        # 分段睡眠以支持快速响应 Ctrl+C
        sleep_seconds = interval_minutes * 60
        sleep_chunk = 5  # 每 5 秒检查一次
        slept = 0
        while slept < sleep_seconds:
            time.sleep(min(sleep_chunk, sleep_seconds - slept))
            slept += sleep_chunk


def run_once() -> None:
    """单次执行（不循环）。"""
    from data_collector.pipeline import run_collection, setup_pipeline_logger
    setup_pipeline_logger()
    count = run_collection()
    logger.info(f"单次采集完成，共写入 {count} 条记录")


def parse_args() -> argparse.Namespace:
    """解析命令行参数。"""
    parser = argparse.ArgumentParser(
        description="数据采集调度器 - 独立于 Flask 的定时爬虫",
    )
    parser.add_argument(
        "--interval", "-i",
        type=int,
        default=DEFAULT_INTERVAL_MINUTES,
        help=f"采集间隔（分钟），默认 {DEFAULT_INTERVAL_MINUTES}",
    )
    parser.add_argument(
        "--once", "-o",
        action="store_true",
        help="只运行一次（不进入循环）",
    )
    return parser.parse_args()


def main():
    """入口函数。"""
    setup_logger()

    # 注册信号处理
    def _signal_handler(signum, frame):
        logger.info(f"收到信号 {signum}，调度器退出中...")
        release_lock()
        sys.exit(0)

    signal.signal(signal.SIGINT, _signal_handler)
    signal.signal(signal.SIGTERM, _signal_handler)

    args = parse_args()

    if args.once:
        run_once()
    else:
        run_scheduled(args.interval)


if __name__ == "__main__":
    main()
