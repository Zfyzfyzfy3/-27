"""售前模块配置：从环境变量 / .env 读取 DeepSeek 与 MySQL 配置。"""

import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")

DEFAULT_BASE_URL = "https://api.deepseek.com"
DEFAULT_MODEL = "deepseek-chat"


def get_api_key() -> str:
    return (os.getenv("LLM_API_KEY") or os.getenv("DEEPSEEK_API_KEY") or "").strip()


def get_base_url() -> str:
    return (os.getenv("LLM_BASE_URL") or DEFAULT_BASE_URL).strip()


def get_model() -> str:
    return (os.getenv("LLM_MODEL") or DEFAULT_MODEL).strip()


def get_timeout() -> float:
    try:
        return float(os.getenv("LLM_TIMEOUT", "45"))
    except ValueError:
        return 45.0


def get_max_steps() -> int:
    try:
        return max(1, min(int(os.getenv("AGENT_MAX_STEPS", "6")), 12))
    except ValueError:
        return 6


def get_database_url() -> str:
    url = (os.getenv("DATABASE_URL") or "").strip()
    if url:
        return url
    host = os.getenv("MYSQL_HOST", "127.0.0.1")
    port = os.getenv("MYSQL_PORT", "3306")
    user = os.getenv("MYSQL_USER", "gra")
    password = os.getenv("MYSQL_PASSWORD", "gra123456")
    database = os.getenv("MYSQL_DATABASE", "gra_tv")
    return f"mysql+pymysql://{user}:{password}@{host}:{port}/{database}?charset=utf8mb4"
