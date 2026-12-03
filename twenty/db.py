import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SQLITE_SCHEMA = HERE / "schema_sqlite.sql"
POSTGRES_SCHEMA = HERE / "schema.sql"
SCHEMA_NAME = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")
PARAM = re.compile(r"%\((\w+)\)s|%s")


def now():
    return datetime.now(timezone.utc)


def stamp(moment=None):
    return (moment or now()).isoformat(timespec="microseconds")


def to_sqlite(query):
    return PARAM.sub(lambda found: f":{found.group(1)}" if found.group(1) else "?", query)


def dict_rows(cursor, row):
    return {column[0]: value for column, value in zip(cursor.description, row)}


class Conn:
    def __init__(self, raw, kind):
        self.raw = raw
        self.kind = kind

    def execute(self, query, params=None):
        if self.kind == "sqlite":
            return self.raw.execute(to_sqlite(query), params if params is not None else ())
        return self.raw.execute(query, params)

    @contextmanager
    def savepoint(self, name="attempt"):
        self.execute(f"SAVEPOINT {name}")
        try:
            yield
        except BaseException:
            self.execute(f"ROLLBACK TO SAVEPOINT {name}")
            self.execute(f"RELEASE SAVEPOINT {name}")
            raise
        self.execute(f"RELEASE SAVEPOINT {name}")


class Database:
    def __init__(self, url, schema=None, max_size=10):
        self.url = url
        self.kind = "postgres" if url.startswith(("postgres://", "postgresql://")) else "sqlite"
        self.schema = schema
        self.saver_conn = None
        if self.kind == "sqlite":
            self._open_sqlite()
        else:
            self._open_postgres(max_size)

    def _open_sqlite(self):
        path = self.url[len("sqlite:///"):] if self.url.startswith("sqlite:///") else self.url
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        raw = self._sqlite_raw()
        try:
            raw.execute("PRAGMA journal_mode = WAL")
            raw.executescript(SQLITE_SCHEMA.read_text(encoding="utf-8"))
        finally:
            raw.close()

    def _sqlite_raw(self):
        raw = sqlite3.connect(self.path, timeout=15, isolation_level=None, check_same_thread=False)
        raw.row_factory = dict_rows
        raw.execute("PRAGMA foreign_keys = ON")
        raw.execute("PRAGMA busy_timeout = 15000")
        return raw

    def _open_postgres(self, max_size):
        import psycopg
        from psycopg import sql
        from psycopg.rows import dict_row
        from psycopg_pool import ConnectionPool

        if self.schema is not None and not SCHEMA_NAME.match(self.schema):
            raise ValueError("Schema names use lower-case letters, digits and underscores.")
        options = {"row_factory": dict_row}
        if self.schema:
            options["options"] = f"-c search_path={self.schema}"
        with psycopg.connect(self.url, autocommit=True, connect_timeout=5) as conn:
            if self.schema:
                conn.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(self.schema)))
                conn.execute(sql.SQL("SET search_path TO {}").format(sql.Identifier(self.schema)))
            conn.execute(POSTGRES_SCHEMA.read_text(encoding="utf-8"))
        self.pool = ConnectionPool(self.url, min_size=1, max_size=max_size, kwargs=options, open=True)
        self.saver_pool = ConnectionPool(
            self.url,
            min_size=1,
            max_size=max_size,
            kwargs={**options, "autocommit": True, "prepare_threshold": 0},
            open=True,
        )

    @contextmanager
    def connect(self):
        if self.kind == "postgres":
            with self.pool.connection() as raw:
                yield Conn(raw, "postgres")
            return
        raw = self._sqlite_raw()
        try:
            raw.execute("BEGIN IMMEDIATE")
            try:
                yield Conn(raw, "sqlite")
            except BaseException:
                raw.execute("ROLLBACK")
                raise
            raw.execute("COMMIT")
        finally:
            raw.close()

    def is_unique_error(self, error):
        if self.kind == "sqlite":
            return isinstance(error, sqlite3.IntegrityError) and "UNIQUE" in str(error)
        from psycopg import errors

        return isinstance(error, errors.UniqueViolation)

    def checkpointer(self):
        if self.kind == "sqlite":
            from langgraph.checkpoint.sqlite import SqliteSaver

            self.saver_conn = sqlite3.connect(self.path, timeout=15, check_same_thread=False)
            return SqliteSaver(self.saver_conn)
        from langgraph.checkpoint.postgres import PostgresSaver

        saver = PostgresSaver(self.saver_pool)
        saver.setup()
        return saver

    def close(self):
        if self.kind == "sqlite":
            if self.saver_conn is not None:
                self.saver_conn.close()
                self.saver_conn = None
            return
        self.pool.close()
        self.saver_pool.close()

    def drop(self):
        self.close()
        if self.kind == "postgres" and self.schema:
            import psycopg
            from psycopg import sql

            with psycopg.connect(self.url, autocommit=True, connect_timeout=5) as conn:
                conn.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(self.schema)))
