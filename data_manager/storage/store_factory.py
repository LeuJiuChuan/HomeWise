import os
from typing import Optional

from data_manager.storage.postgres_cache_store import PostgresCacheStore
from data_manager.storage.postgres_connection import PostgresConnection
from data_manager.storage.postgres_result_store import PostgresResultStore


class StoreFactory:
    """Builds the Supabase (PostgreSQL) stores for past searches, the AI cache and accounts.

    All three share one connection from DATABASE_URL. Nothing connects here; each store
    connects on first use and reports a clear error if the database cannot be reached.
    """

    @staticmethod
    def create(environ: Optional[dict] = None, connect=None) -> tuple:
        """Returns (result_store, cache_store, user_store)."""
        from data_manager.users.postgres_user_store import PostgresUserStore  # avoids a circular import

        environ = os.environ if environ is None else environ
        connection = PostgresConnection.from_environ(environ, connect)
        return (PostgresResultStore(connection), PostgresCacheStore(connection),
                PostgresUserStore(connection))
