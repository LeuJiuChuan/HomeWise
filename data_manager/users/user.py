from datetime import datetime
from typing import Optional


class User:
    """One account. Only a salted hash of the password is ever kept, never the password.
    `searches` lists the query_ids of this user's saved searches, so each buyer only sees their own."""

    def __init__(self, username: str, password_hash: str, salt: str, created: Optional[str] = None,
                 searches: Optional[list[str]] = None):
        self.username = username
        self._password_hash = password_hash
        self._salt = salt
        self.created = created or datetime.now().isoformat(timespec="seconds")
        self.searches: list[str] = list(searches or [])

    @property
    def password_hash(self) -> str:
        return self._password_hash

    @property
    def salt(self) -> str:
        return self._salt

    def to_dict(self) -> dict:
        return {"username": self.username, "password_hash": self._password_hash,
                "salt": self._salt, "created": self.created, "searches": self.searches}

    @classmethod
    def from_dict(cls, data: dict) -> "User":
        return cls(data["username"], data["password_hash"], data["salt"], data.get("created"),
                   data.get("searches", []))
