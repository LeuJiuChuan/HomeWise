from typing import Optional

from data_manager.storage.storage_error import StorageError


class PostgresConnection:
    """One lazily opened PostgreSQL (Supabase) connection shared by the Postgres stores.

    The connect function is injected, so tests pass a fake and never need a real database.
    With no URL every call fails with a clear message instead of silently saving elsewhere.
    """

    def __init__(self, url: str, connect=None):
        self._url = (url or "").strip()
        self._connect = connect or self._psycopg_connect
        self._conn = None

    @classmethod
    def from_environ(cls, environ: dict, connect=None) -> "PostgresConnection":
        """Build from the DATABASE_URL environment variable (an empty URL fails on use)."""
        return cls(environ.get("DATABASE_URL", ""), connect)

    @property
    def configured(self) -> bool:
        return bool(self._url)

    @staticmethod
    def _psycopg_connect(url: str):
        import psycopg  # imported here so the app still starts when psycopg is not installed
        # prepare_threshold=None: Supabase's pooler (pgbouncer) does not allow prepared statements
        return psycopg.connect(url, autocommit=True, connect_timeout=5, prepare_threshold=None)

    def run(self, sql: str, params: tuple = ()):
        """Run one statement. Returns (rows, rowcount). Raises on any database problem."""
        if not self._url:
            raise StorageError("DATABASE_URL is not set")
        if self._conn is None:
            self._conn = self._connect(self._url)
        try:
            with self._conn.cursor() as cursor:
                cursor.execute(sql, params)
                rows = cursor.fetchall() if cursor.description else []
                return rows, cursor.rowcount
        except Exception:
            self._conn = None   # reconnect on the next call
            raise


class PostgresTable:
    """Base for the Supabase stores: owns one table and creates it on first use.

    If the database was down at start-up, the table is created on the next successful call,
    so the app recovers on its own once the database is reachable again.
    """

    CREATE_TABLE = ""

    def __init__(self, connection: PostgresConnection):
        self._db = connection
        self._ready = False

    def prepare(self) -> str:
        """Make sure the table exists. Returns a warning ('' if fine)."""
        try:
            self._ensure_table()
            return ""
        except Exception as error:
            return f"Could not connect to the Supabase database ({error})."

    def _ensure_table(self) -> None:
        if not self._ready:
            self._db.run(self.CREATE_TABLE)
            self._ready = True

    def _run(self, sql: str, params: tuple = ()):
        self._ensure_table()
        return self._db.run(sql, params)


def describe(error: Exception) -> Optional[str]:
    """Short text for a database error, used inside user-facing messages."""
    return str(error) or type(error).__name__
