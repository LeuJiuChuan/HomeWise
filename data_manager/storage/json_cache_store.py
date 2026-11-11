from typing import Optional

from data_manager.storage.json_file import JsonFile


class JsonCacheStore:
    """The AI response cache (query -> validated response) kept in ai_cache.json."""

    def __init__(self, path: str):
        self._file = JsonFile(path)

    def load(self) -> tuple[dict, str]:
        return self._file.load({})

    def save(self, cache: dict) -> Optional[str]:
        return self._file.save(cache)
