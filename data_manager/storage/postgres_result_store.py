import json
from typing import Optional

from data_manager.storage.postgres_connection import PostgresConnection
from data_manager.storage.result_store import ResultStore


class PostgresResultStore(ResultStore):
    """Saved searches kept in a PostgreSQL table (a second ResultStore, next to JsonResultStore).

    The app only uses the ResultStore interface, so swapping JSON for a database
    changes nothing in the search flow (open/closed + Liskov).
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

    def __init__(self, connection: PostgresConnection):
        self._db = connection

    def load(self) -> str:
        """Make sure the table exists. Returns a warning ('' if fine)."""
        try:
            self._db.run(self.CREATE_TABLE)
            return ""
        except Exception as error:
            return f"Could not connect to the database ({error})."

    def count(self) -> int:
        rows, _ = self._db.run("SELECT COUNT(*) FROM past_searches")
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
            self._db.run(sql, params)
            return None
        except Exception as error:
            return f"Could not save the search to the database ({error})."

    def get_all(self) -> list[dict]:
        try:
            rows, _ = self._db.run(
                "SELECT query_id, query_text, criteria, result, note FROM past_searches"
                " ORDER BY created_at, query_id")
        except Exception:
            return []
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
            _, changed = self._db.run(
                "UPDATE past_searches SET note = %s WHERE query_id = %s", (note.strip(), query_id))
            if changed == 0:
                return f"No saved search with id {query_id}."
            return None
        except Exception as error:
            return f"Could not update the note in the database ({error})."

    def delete(self, query_id: str) -> Optional[str]:
        try:
            _, removed = self._db.run("DELETE FROM past_searches WHERE query_id = %s", (query_id,))
        except Exception as error:
            return f"Could not delete the search from the database ({error})."
        return None if removed else f"No saved search with id {query_id}."
