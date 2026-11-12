from typing import Optional


class PostgresConnection:
    """One lazily opened PostgreSQL (Supabase) connection shared by the Postgres stores.

    The connect function is injected, so tests pass a fake and never need a real database.
    """

    def __init__(self, url: str, connect=None):
        self._url = url
        self._connect = connect or self._psycopg_connect
        self._conn = None

    @classmethod
    def from_environ(cls, environ: dict, connect=None) -> Optional["PostgresConnection"]:
        """Build from the DATABASE_URL environment variable. None when it is not set."""
        url = environ.get("DATABASE_URL", "").strip()
        return cls(url, connect) if url else None

    @staticmethod
    def _psycopg_connect(url: str):
        import psycopg  # imported here so the app still runs when psycopg is not installed
        # prepare_threshold=None: Supabase's pooler (pgbouncer) does not allow prepared statements
        return psycopg.connect(url, autocommit=True, connect_timeout=5, prepare_threshold=None)

    def run(self, sql: str, params: tuple = ()):
        """Run one statement. Returns (rows, rowcount). Raises on any database problem."""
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
