from typing import Optional

from data_manager.users import User, UserStore
from logic_manager.auth.password_hasher import PasswordHasher


class AuthService:
    """Registers and logs in users. Association: it uses a UserStore it is given
    (any store works, JSON now or MySQL later) but does not own it."""

    def __init__(self, store: UserStore, hasher: Optional[PasswordHasher] = None):
        self._store = store
        self._hasher = hasher or PasswordHasher()

    def register(self, username: str, password: str) -> tuple[Optional[User], Optional[str]]:
        """Create an account. Returns (user, None) or (None, error)."""
        salt = self._hasher.new_salt()
        user = User(username.lower(), self._hasher.hash(password, salt), salt)
        error = self._store.add(user)
        return (None, error) if error else (user, None)

    def login(self, username: str, password: str) -> tuple[Optional[User], Optional[str]]:
        """Check a log in. Returns (user, None) or (None, error)."""
        user = self._store.get(username)
        # same message either way, so nobody can find out which usernames exist
        if user is None or not self._hasher.verify(password, user.salt, user.password_hash):
            return None, "Incorrect username or password."
        return user, None
