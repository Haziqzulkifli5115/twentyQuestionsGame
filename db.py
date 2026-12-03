import re
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

import psycopg
from psycopg import sql
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

SCHEMA = (Path(__file__).resolve().parent / "schema.sql").read_text(encoding="utf-8")

SCHEMA_NAME = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


def now():
    return datetime.now(timezone.utc)


class Database:
    def __init__(self, url, schema=None, max_size=10):
        if schema is not None and not SCHEMA_NAME.match(schema):
            raise ValueError("Schema names use lower-case letters, digits and underscores.")
        self.url = url
        self.schema = schema
        options = {"row_factory": dict_row}
        if schema:
            options["options"] = f"-c search_path={schema}"
        with psycopg.connect(url, autocommit=True, connect_timeout=5) as conn:
            if schema:
                conn.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(schema)))
                conn.execute(sql.SQL("SET search_path TO {}").format(sql.Identifier(schema)))
            conn.execute(SCHEMA)
        self.pool = ConnectionPool(url, min_size=1, max_size=max_size, kwargs=options, open=True)
        self.saver_pool = ConnectionPool(
            url,
            min_size=1,
            max_size=max_size,
            kwargs={**options, "autocommit": True, "prepare_threshold": 0},
            open=True,
        )

    @contextmanager
    def connect(self):
        with self.pool.connection() as conn:
            yield conn

    def close(self):
        self.pool.close()
        self.saver_pool.close()

    def drop(self):
        self.close()
        if self.schema:
            with psycopg.connect(self.url, autocommit=True, connect_timeout=5) as conn:
                conn.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(self.schema)))
