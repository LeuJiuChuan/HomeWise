import json
from typing import Optional

from data_manager.storage.postgres_connection import PostgresTable, describe
from data_manager.storage.storage_error import StorageError
from data_manager.users.user import User
from data_manager.users.user_store import UserStore


class PostgresUserStore(PostgresTable, UserStore):
    """Accounts kept in the Supabase `app_users` table (one row per user).

    Nothing is cached in memory, so every server instance sees the same accounts.
    """

    CREATE_TABLE = (
        "CREATE TABLE IF NOT EXISTS app_users ("
        " username TEXT PRIMARY KEY,"
        " password_hash TEXT NOT NULL,"
        " salt TEXT NOT NULL,"
        " created TEXT NOT NULL,"
        " searches JSONB NOT NULL DEFAULT '[]'::jsonb)"
    )

    def load(self) -> str:
        return self.prepare()

    def get(self, username: str) -> Optional[User]:
        try:
            rows, _ = self._run(
                "SELECT username, password_hash, salt, created, searches FROM app_users"
                " WHERE username = %s", (username.lower(),))
        except Exception as error:
            raise StorageError(
                f"Could not reach the Supabase database to check the account ({describe(error)}).") from error
        if not rows:
            return None
        name, password_hash, salt, created, searches = rows[0]
        if isinstance(searches, (str, bytes)):
            searches = json.loads(searches)
        return User(name, password_hash, salt, created, searches or [])

    def add(self, user: User) -> Optional[str]:
        try:
            _, added = self._run(
                "INSERT INTO app_users (username, password_hash, salt, created, searches)"
                " VALUES (%s, %s, %s, %s, %s::jsonb) ON CONFLICT (username) DO NOTHING",
                (user.username.lower(), user.password_hash, user.salt, user.created,
                 json.dumps(user.searches)))
        except Exception as error:
            return f"Could not create the account: the Supabase database is unavailable ({describe(error)})."
        return None if added else f"The username '{user.username}' is already taken."

    def update(self, user: User) -> Optional[str]:
        try:
            _, changed = self._run(
                "UPDATE app_users SET password_hash = %s, salt = %s, created = %s, searches = %s::jsonb"
                " WHERE username = %s",
                (user.password_hash, user.salt, user.created, json.dumps(user.searches),
                 user.username.lower()))
        except Exception as error:
            return f"Could not update the account in the Supabase database ({describe(error)})."
        return None if changed else f"No account called '{user.username}'."

    def delete(self, username: str) -> Optional[str]:
        try:
            _, removed = self._run("DELETE FROM app_users WHERE username = %s", (username.lower(),))
        except Exception as error:
            return f"Could not delete the account from the Supabase database ({describe(error)})."
        return None if removed else f"No account called '{username}'."
