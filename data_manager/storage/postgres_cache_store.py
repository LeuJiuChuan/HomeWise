import json
from typing import Optional

from data_manager.storage.postgres_connection import PostgresConnection


class PostgresCacheStore:
    """The AI response cache kept in a PostgreSQL table. Same load()/save() as JsonCacheStore,
    so AIManager can use either one."""

    CREATE_TABLE = (
        "CREATE TABLE IF NOT EXISTS ai_cache ("
        " cache_key TEXT PRIMARY KEY,"
        " response JSONB NOT NULL,"
        " created_at TIMESTAMPTZ NOT NULL DEFAULT now())"
    )

    def __init__(self, connection: PostgresConnection):
        self._db = connection
        self._stored: set[str] = set()   # keys already in the table, so save() only adds new ones

    def prepare(self) -> str:
        """Make sure the table exists. Returns a warning ('' if fine)."""
        try:
            self._db.run(self.CREATE_TABLE)
            return ""
        except Exception as error:
            return f"Could not connect to the database ({error})."

    def count(self) -> int:
        rows, _ = self._db.run("SELECT COUNT(*) FROM ai_cache")
        return int(rows[0][0])

    def load(self) -> tuple[dict, str]:
        try:
            rows, _ = self._db.run("SELECT cache_key, response FROM ai_cache")
        except Exception as error:
            return {}, f"Could not read the AI cache from the database ({error})."
        cache = {key: json.loads(value) if isinstance(value, (str, bytes)) else value
                 for key, value in rows}
        self._stored = set(cache)
        return cache, ""

    def save(self, cache: dict) -> Optional[str]:
        try:
            for key, value in cache.items():
                if key in self._stored:
                    continue
                self._db.run(
                    "INSERT INTO ai_cache (cache_key, response) VALUES (%s, %s::jsonb)"
                    " ON CONFLICT (cache_key) DO UPDATE SET response = EXCLUDED.response",
                    (key, json.dumps(value)))
                self._stored.add(key)
            return None
        except Exception as error:
            return f"Could not save the AI cache to the database ({error})."
