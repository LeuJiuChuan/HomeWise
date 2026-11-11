from typing import Optional

from data_manager.storage.json_file import JsonFile
from data_manager.storage.result_store import ResultStore


class JsonResultStore(ResultStore):
    """Saved searches kept in results.json (composition: it owns its JsonFile)."""

    def __init__(self, path: str):
        self._file = JsonFile(path)
        self._entries: list[dict] = []

    def load(self) -> str:
        self._entries, warning = self._file.load([])
        return warning

    def save(self, entry: dict) -> Optional[str]:
        self._entries = [e for e in self._entries if e.get("query_id") != entry["query_id"]]
        self._entries.append(entry)
        return self._file.save(self._entries)

    def get_all(self) -> list[dict]:
        return list(self._entries)

    def update_note(self, query_id: str, note: str) -> Optional[str]:
        for entry in self._entries:
            if entry.get("query_id") == query_id:
                entry["note"] = note.strip()
                return self._file.save(self._entries)
        return f"No saved search with id {query_id}."

    def delete(self, query_id: str) -> Optional[str]:
        kept = [e for e in self._entries if e.get("query_id") != query_id]
        if len(kept) == len(self._entries):
            return f"No saved search with id {query_id}."
        self._entries = kept
        return self._file.save(self._entries)
