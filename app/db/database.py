# -*- coding: utf-8 -*-
"""数据库连接与基础操作（SQLite，零配置，删掉 meeting.db 即重置）。"""
import sqlite3
from contextlib import contextmanager

from app.config import DB_PATH
from app.db.schema import build_ddl


def _raw_conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def connect():
    """一次事务：正常提交，异常回滚，最后关连接。"""
    conn = _raw_conn()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with connect() as conn:
        for stmt in build_ddl():
            conn.execute(stmt)


def query(sql: str, params: tuple = ()) -> list:
    with connect() as conn:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]


def query_one(sql: str, params: tuple = ()):
    with connect() as conn:
        row = conn.execute(sql, params).fetchone()
        return dict(row) if row else None


def execute(sql: str, params: tuple = ()) -> int:
    """返回 lastrowid（自增表）或受影响行数。"""
    with connect() as conn:
        cur = conn.execute(sql, params)
        return cur.lastrowid if cur.lastrowid else cur.rowcount


def scalar(sql: str, params: tuple = ()):
    with connect() as conn:
        row = conn.execute(sql, params).fetchone()
        return row[0] if row else None
