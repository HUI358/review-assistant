#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""统一配置管理：环境变量优先，保留本地开发默认值。

用法：
    from config import DB, OPENAI_API_KEY, OPENAI_BASE_URL, OPENAI_MODEL, HOST, PORT
"""
import os

# 轻量读取 .env（不依赖第三方库）：文件中的值仅作为环境变量缺省补充
_env_path = os.path.join(os.path.dirname(__file__), ".env")
if os.path.exists(_env_path):
    with open(_env_path, "r", encoding="utf-8") as _f:
        for _line in _f:
            _line = _line.strip()
            if not _line or _line.startswith("#") or "=" not in _line:
                continue
            _k, _v = _line.split("=", 1)
            os.environ.setdefault(_k.strip(), _v.strip().strip('"').strip("'"))


def _int(name, default):
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


# MySQL 连接配置（默认值 = 当前本地环境）
DB = dict(
    host=os.environ.get("DB_HOST", "127.0.0.1"),
    port=_int("DB_PORT", 3306),
    user=os.environ.get("DB_USER", "root"),
    password=os.environ.get("DB_PASSWORD", ""),
    database=os.environ.get("DB_NAME", "review_assistant"),
    charset="utf8mb4",
)

# LLM（OpenAI 兼容接口）
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
OPENAI_BASE_URL = os.environ.get("OPENAI_BASE_URL", "https://llm.markyin.com/v1")
OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "deepseek-v4-pro")

# 服务监听
HOST = os.environ.get("HOST", "127.0.0.1")
PORT = _int("PORT", 5001)

# 查重时间窗口（分钟）
DEDUP_WINDOW_MINUTES = _int("DEDUP_WINDOW_MINUTES", 60)
