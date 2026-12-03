import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable, Optional

from backend import config


class DatabaseWrapper:
    """Unified DB connection wrapper supporting SQLite (default) and PostgreSQL."""

    def __init__(self, conn: Any, is_postgres: bool) -> None:
        self.conn = conn
        self.is_postgres = is_postgres

    def _adapt_sql(self, sql: str) -> str:
        if not self.is_postgres:
            return sql
        return sql.replace("?", "%s")

    def execute(self, sql: str, params: Iterable[Any] = ()) -> Any:
        adapted = self._adapt_sql(sql)
        cur = self.conn.cursor()
        cur.execute(adapted, tuple(params))
        return cur

    def insert(self, sql: str, params: Iterable[Any] = ()) -> int:
        if self.is_postgres:
            adapted = self._adapt_sql(sql)
            if not re.search(r"\bRETURNING\b", adapted, re.IGNORECASE):
                adapted = adapted.rstrip().rstrip(";") + " RETURNING id"
            cur = self.conn.cursor()
            cur.execute(adapted, tuple(params))
            row = cur.fetchone()
            return int(row["id"] if isinstance(row, dict) else row[0])
        cur = self.conn.cursor()
        cur.execute(sql, tuple(params))
        return int(cur.lastrowid)

    def fetchone(self, sql: str, params: Iterable[Any] = ()) -> Optional[dict]:
        cur = self.execute(sql, params)
        row = cur.fetchone()
        if row is None:
            return None
        if isinstance(row, dict):
            return dict(row)
        cols = [d[0] for d in cur.description]
        return dict(zip(cols, row))

    def fetchall(self, sql: str, params: Iterable[Any] = ()) -> list[dict]:
        cur = self.execute(sql, params)
        rows = cur.fetchall()
        if not rows:
            return []
        if isinstance(rows[0], dict):
            return [dict(r) for r in rows]
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in rows]

    def commit(self) -> None:
        self.conn.commit()

    def rollback(self) -> None:
        self.conn.rollback()


def is_postgres_configured() -> bool:
    return config.DATABASE_URL.startswith(("postgres://", "postgresql://"))


def _connect() -> DatabaseWrapper:
    if is_postgres_configured():
        import psycopg
        from psycopg.rows import dict_row

        conn = psycopg.connect(config.DATABASE_URL, row_factory=dict_row)
        return DatabaseWrapper(conn, is_postgres=True)

    db_path = Path(config.SQLITE_PATH)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=15.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return DatabaseWrapper(conn, is_postgres=False)


@contextmanager
def get_db():
    db = _connect()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.conn.close()


def init_schema() -> None:
    schema_file = (
        config.DATABASE_DIR / "schema_postgresql.sql"
        if is_postgres_configured()
        else config.DATABASE_DIR / "schema_sqlite.sql"
    )
    sql_script = schema_file.read_text(encoding="utf-8")
    with get_db() as db:
        if db.is_postgres:
            cur = db.conn.cursor()
            cur.execute(sql_script)
        else:
            db.conn.executescript(sql_script)
