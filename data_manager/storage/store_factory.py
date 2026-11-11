import os
from typing import Optional

from data_manager.storage.json_cache_store import JsonCacheStore
from data_manager.storage.json_result_store import JsonResultStore
from data_manager.storage.postgres_cache_store import PostgresCacheStore
from data_manager.storage.postgres_connection import PostgresConnection
from data_manager.storage.postgres_result_store import PostgresResultStore
from data_manager.storage.result_store import ResultStore


class FallbackJsonResultStore(JsonResultStore):
    """A JsonResultStore that also reports why the database was not used (shown once, at start-up)."""

    def __init__(self, path: str, notice: str):
        super().__init__(path)
        self._notice = notice

    def load(self) -> str:
        warning = super().load()
        return f"{self._notice} {warning}".strip()


class StoreFactory:
    """Chooses where saved searches and the AI cache live.

    DATABASE_URL set and reachable -> the Supabase / PostgreSQL database
                                      (existing JSON data is copied in the first time).
    Otherwise                      -> the JSON files, so the app, Docker and CI still run.
    """

    @staticmethod
    def create(results_path: str, cache_path: str, environ: Optional[dict] = None,
               connect=None) -> tuple[ResultStore, object]:
        """Returns (result_store, cache_store). Each has the usual store methods."""
        environ = os.environ if environ is None else environ
        connection = PostgresConnection.from_environ(environ, connect)
        if connection is None:
            return JsonResultStore(results_path), JsonCacheStore(cache_path)

        result_store = PostgresResultStore(connection)
        cache_store = PostgresCacheStore(connection)
        problem = result_store.load() or cache_store.prepare()
        if problem:
            return (FallbackJsonResultStore(results_path, f"{problem} Using the JSON files instead."),
                    JsonCacheStore(cache_path))
        StoreFactory._import_json(results_path, cache_path, result_store, cache_store)
        return result_store, cache_store

    @staticmethod
    def _import_json(results_path: str, cache_path: str,
                     result_store: PostgresResultStore, cache_store: PostgresCacheStore) -> None:
        """First run only: copy the existing JSON files into empty database tables."""
        try:
            if result_store.count() == 0:
                old_results = JsonResultStore(results_path)
                old_results.load()
                for entry in old_results.get_all():
                    result_store.save(entry)
            if cache_store.count() == 0:
                old_cache, _ = JsonCacheStore(cache_path).load()
                cache_store.save(old_cache)
        except Exception:
            pass   # importing is a convenience; never stop the app because of it
