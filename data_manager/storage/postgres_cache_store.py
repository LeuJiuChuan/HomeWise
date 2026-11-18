import json
from typing import Optional

from data_manager.storage.postgres_connection import PostgresTable, describe


class PostgresCacheStore(PostgresTable):
    """The AI response cache (query -> validated response) kept in the Supabase `ai_cache` table."""

    CREATE_TABLE = (
        "CREATE TABLE IF NOT EXISTS ai_cache ("
        " cache_key TEXT PRIMARY KEY,"
        " response JSONB NOT NULL,"
        " created_at TIMESTAMPTZ NOT NULL DEFAULT now())"
    )

    def __init__(self, connection):
        super().__init__(connection)
        self._stored: set[str] = set()   # keys already in the table, so save() only adds new ones

    def count(self) -> int:
        rows, _ = self._run("SELECT COUNT(*) FROM ai_cache")
        return int(rows[0][0])

    def load(self) -> tuple[dict, str]:
        try:
            rows, _ = self._run("SELECT cache_key, response FROM ai_cache")
        except Exception as error:
            return {}, f"Could not read the AI cache from the Supabase database ({describe(error)})."
        cache = {key: json.loads(value) if isinstance(value, (str, bytes)) else value
                 for key, value in rows}
        self._stored = set(cache)
        return cache, ""

    def save(self, cache: dict) -> Optional[str]:
        try:
            for key, value in cache.items():
                if key in self._stored:
                    continue
                self._run(
                    "INSERT INTO ai_cache (cache_key, response) VALUES (%s, %s::jsonb)"
                    " ON CONFLICT (cache_key) DO UPDATE SET response = EXCLUDED.response",
                    (key, json.dumps(value)))
                self._stored.add(key)
            return None
        except Exception as error:
            return f"Could not save the AI cache to the Supabase database ({describe(error)})."
