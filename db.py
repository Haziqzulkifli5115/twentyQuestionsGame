import re
from contextlib import contextmanager
from datetime import datetime, timezone

import psycopg
from psycopg import sql
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL CHECK (email = lower(email)),
    username TEXT NOT NULL,
    in_game_id TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT users_email_key UNIQUE (email),
    CONSTRAINT users_in_game_id_key UNIQUE (in_game_id)
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL
);
CREATE TABLE IF NOT EXISTS password_resets (
    token_hash TEXT PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at TIMESTAMPTZ NOT NULL
);
CREATE TABLE IF NOT EXISTS games (
    id TEXT PRIMARY KEY,
    seq BIGINT GENERATED ALWAYS AS IDENTITY,
    user_id BIGINT REFERENCES users(id) ON DELETE CASCADE,
    secret_id TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'playing' CHECK (status IN ('playing', 'won', 'lost')),
    used INTEGER NOT NULL DEFAULT 0,
    input_tokens BIGINT NOT NULL DEFAULT 0,
    output_tokens BIGINT NOT NULL DEFAULT 0,
    cost_usd DOUBLE PRECISION NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS games_by_user ON games (user_id, seq);
CREATE INDEX IF NOT EXISTS sessions_by_user ON sessions (user_id);
"""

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
