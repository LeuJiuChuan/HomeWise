"""Saved searches and the AI cache: JSON files, or a PostgreSQL database (Supabase) when DATABASE_URL is set."""

from data_manager.storage.json_file import JsonFile
from data_manager.storage.result_store import ResultStore
from data_manager.storage.json_result_store import JsonResultStore
from data_manager.storage.json_cache_store import JsonCacheStore
from data_manager.storage.postgres_connection import PostgresConnection
from data_manager.storage.postgres_result_store import PostgresResultStore
from data_manager.storage.postgres_cache_store import PostgresCacheStore
from data_manager.storage.store_factory import FallbackJsonResultStore, StoreFactory