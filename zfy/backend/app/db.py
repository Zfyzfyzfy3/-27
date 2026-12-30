"""MySQL 连接管理（SQLAlchemy + PyMySQL）。"""

from typing import Any, Optional

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from . import config

_engine: Optional[Engine] = None


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        _engine = create_engine(
            config.get_database_url(),
            pool_pre_ping=True,
            pool_recycle=3600,
            pool_size=5,
            max_overflow=5,
        )
    return _engine


def dispose_engine() -> None:
    """测试或配置变更后重建连接池。"""
    global _engine
    if _engine is not None:
        _engine.dispose()
        _engine = None


def query_all(sql: str, params: Optional[dict[str, Any]] = None) -> list[dict]:
    with get_engine().connect() as conn:
        result = conn.execute(text(sql), params or {})
        return [dict(row) for row in result.mappings()]


def query_one(sql: str, params: Optional[dict[str, Any]] = None) -> Optional[dict]:
    rows = query_all(sql, params)
    return rows[0] if rows else None
