from abc import ABC, abstractmethod
from typing import Optional

from data_manager.users.user import User


class UserStore(ABC):
    """Interface for user accounts. AuthService only talks to this type
    (PostgresUserStore keeps them in Supabase; tests can pass their own).

    get() raises StorageError when the database cannot be reached, so the
    search helpers below raise it too; the other methods return an error message."""

    @abstractmethod
    def load(self) -> str:
        """Read accounts into the store. Returns a warning ('' if fine)."""

    @abstractmethod
    def get(self, username: str) -> Optional[User]:
        """The account with this username, or None."""

    @abstractmethod
    def add(self, user: User) -> Optional[str]:
        """Save a new account. Returns an error (e.g. username taken) or None."""

    @abstractmethod
    def update(self, user: User) -> Optional[str]:
        """Replace an existing account, e.g. after a password change. Returns an error or None."""

    @abstractmethod
    def delete(self, username: str) -> Optional[str]:
        """Remove an account. Returns an error or None."""

    def add_search(self, username: str, query_id: str) -> Optional[str]:
        """Link a saved search to a user. Written once here and inherited by every store,
        because it only needs get() and update()."""
        user = self.get(username)
        if user is None:
            return f"No account called '{username}'."
        if query_id in user.searches:
            return None
        user.searches.append(query_id)
        return self.update(user)

    def remove_search(self, username: str, query_id: str) -> Optional[str]:
        """Unlink a deleted search from its user."""
        user = self.get(username)
        if user is None or query_id not in user.searches:
            return None
        user.searches.remove(query_id)
        return self.update(user)

    def search_ids(self, username: str) -> set[str]:
        """The query_ids of a user's saved searches (empty if the user does not exist)."""
        user = self.get(username)
        return set(user.searches) if user else set()
