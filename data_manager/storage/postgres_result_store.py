import json
from typing import Optional

from data_manager.storage.postgres_connection import PostgresTable, describe
from data_manager.storage.result_store import ResultStore
from data_manager.storage.storage_error import StorageError


class PostgresResultStore(PostgresTable, ResultStore):
    """Past searches kept in the Supabase `past_searches` table.

    There is no local fallback: if the database cannot be reached, saving returns an error
    message and reading raises StorageError, so the user is told the search was not saved.
    """

    CREATE_TABLE = (
        "CREATE TABLE IF NOT EXISTS past_searches ("
        " query_id TEXT PRIMARY KEY,"
        " query_text TEXT NOT NULL,"
        " criteria JSONB NOT NULL,"
        " result JSONB NOT NULL,"
        " note TEXT,"
        " created_at TIMESTAMPTZ NOT NULL DEFAULT now())"
    )

    def load(self) -> str:
        """Make sure the table exists. Returns a warning ('' if fine)."""
        return self.prepare()

    def count(self) -> int:
        rows, _ = self._run("SELECT COUNT(*) FROM past_searches")
        return int(rows[0][0])

    def save(self, entry: dict) -> Optional[str]:
        sql = (
            "INSERT INTO past_searches (query_id, query_text, criteria, result, note)"
            " VALUES (%s, %s, %s::jsonb, %s::jsonb, %s)"
            " ON CONFLICT (query_id) DO UPDATE SET query_text = EXCLUDED.query_text,"
            " criteria = EXCLUDED.criteria, result = EXCLUDED.result,"
            " note = COALESCE(EXCLUDED.note, past_searches.note), created_at = now()"
        )
        params = (entry["query_id"], entry["query"], json.dumps(entry["criteria"]),
                  json.dumps(entry["result"]), entry.get("note"))
        try:
            self._run(sql, params)
            return None
        except Exception as error:
            return f"Could not save the search to the Supabase database ({describe(error)})."

    def get_all(self) -> list[dict]:
        try:
            rows, _ = self._run(
                "SELECT query_id, query_text, criteria, result, note FROM past_searches"
                " ORDER BY created_at, query_id")
        except Exception as error:
            raise StorageError(
                f"Could not load past searches from the Supabase database ({describe(error)}).") from error
        entries = []
        for query_id, query_text, criteria, result, note in rows:
            entry = {
                "query_id": query_id,
                "query": query_text,
                "criteria": json.loads(criteria) if isinstance(criteria, (str, bytes)) else criteria,
                "result": json.loads(result) if isinstance(result, (str, bytes)) else result,
            }
            if note:
                entry["note"] = note
            entries.append(entry)
        return entries

    def update_note(self, query_id: str, note: str) -> Optional[str]:
        try:
            _, changed = self._run(
                "UPDATE past_searches SET note = %s WHERE query_id = %s", (note.strip(), query_id))
        except Exception as error:
            return f"Could not update the note in the Supabase database ({describe(error)})."
        return None if changed else f"No saved search with id {query_id}."

    def delete(self, query_id: str) -> Optional[str]:
        try:
            _, removed = self._run("DELETE FROM past_searches WHERE query_id = %s", (query_id,))
        except Exception as error:
            return f"Could not delete the search from the Supabase database ({describe(error)})."
        return None if removed else f"No saved search with id {query_id}."
