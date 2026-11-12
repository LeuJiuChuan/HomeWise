from typing import Optional

from data_manager.storage.json_file import JsonFile
from data_manager.users.user import User
from data_manager.users.user_store import UserStore


class JsonUserStore(UserStore):
    """Accounts kept in users.json as {username: account} (composition: it owns its JsonFile)."""

    def __init__(self, path: str):
        self._file = JsonFile(path)
        self._users: dict[str, dict] = {}

    def load(self) -> str:
        self._users, warning = self._file.load({})  # missing file = no users yet
        return warning

    def get(self, username: str) -> Optional[User]:
        data = self._users.get(username.lower())
        return User.from_dict(data) if data else None

    def add(self, user: User) -> Optional[str]:
        key = user.username.lower()
        if key in self._users:
            return f"The username '{user.username}' is already taken."
        self._users[key] = user.to_dict()
        return self._file.save(self._users)

    def update(self, user: User) -> Optional[str]:
        key = user.username.lower()
        if key not in self._users:
            return f"No account called '{user.username}'."
        self._users[key] = user.to_dict()
        return self._file.save(self._users)

    def delete(self, username: str) -> Optional[str]:
        if self._users.pop(username.lower(), None) is None:
            return f"No account called '{username}'."
        return self._file.save(self._users)
