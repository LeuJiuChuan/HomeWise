import re
from typing import Optional


class AccountRules:
    """The one place the username and password rules are defined.

    Used by AuthService (checks on the server), AuthIO (CLI prompts) and, through
    GET /api/account-rules, the website's live hints. Change a number here and every
    part of the app follows.
    """

    MIN_USERNAME_LENGTH = 4
    MAX_USERNAME_LENGTH = 20
    USERNAME_CHARACTERS = r"^[A-Za-z0-9_]+$"  # letters, digits or _ only
    MIN_PASSWORD_LENGTH = 8
    MAX_PASSWORD_LENGTH = 20

    def __init__(self):
        self._username_pattern = re.compile(self.USERNAME_CHARACTERS)

    @property
    def username_rule(self) -> str:
        return (f"{self.MIN_USERNAME_LENGTH}-{self.MAX_USERNAME_LENGTH} characters. "
                "Letters, numbers and _ only. No spaces or symbols (like @ . -).")

    @property
    def password_rule(self) -> str:
        return f"{self.MIN_PASSWORD_LENGTH}-{self.MAX_PASSWORD_LENGTH} characters, no spaces."

    def username_problem(self, username: str) -> Optional[str]:
        """Says exactly what is wrong with a new username, or None if it is fine."""
        name = username or ""
        if len(name) < self.MIN_USERNAME_LENGTH:
            return f"Username is too short ({len(name)}/{self.MIN_USERNAME_LENGTH} characters minimum)."
        if len(name) > self.MAX_USERNAME_LENGTH:
            return f"Username is too long ({len(name)}/{self.MAX_USERNAME_LENGTH} characters maximum)."
        if not self._username_pattern.match(name):
            return "Username can only use letters, numbers and _ (no spaces or symbols like @ . -)."
        return None

    def password_problem(self, password: str) -> Optional[str]:
        """Says exactly what is wrong with a new password, or None if it is fine."""
        password = password or ""
        if len(password) < self.MIN_PASSWORD_LENGTH:
            return f"Password is too short ({len(password)}/{self.MIN_PASSWORD_LENGTH} characters minimum)."
        if len(password) > self.MAX_PASSWORD_LENGTH:
            return f"Password is too long ({len(password)}/{self.MAX_PASSWORD_LENGTH} characters maximum)."
        if " " in password:
            return "Password cannot contain spaces."
        return None

    def to_dict(self) -> dict:
        """The rules as data, for the website."""
        return {
            "min_username_length": self.MIN_USERNAME_LENGTH,
            "max_username_length": self.MAX_USERNAME_LENGTH,
            "username_characters": self.USERNAME_CHARACTERS,
            "min_password_length": self.MIN_PASSWORD_LENGTH,
            "max_password_length": self.MAX_PASSWORD_LENGTH,
            "username_rule": self.username_rule,
            "password_rule": self.password_rule,
        }
