"""
data_collector — 独立数据采集系统。

与 Flask Web 服务解耦，只负责 "从平台拿数据 → 洗干净 → 存入 price_records 表"。
不参与 K 线计算，不依赖 app.py。
"""
__version__ = "0.1.0"
