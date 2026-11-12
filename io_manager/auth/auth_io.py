"""AuthIO: log in / register screens. Only collects and checks the *format* of input;
whether a password is correct is decided by AuthService (logic_manager), and accounts
are stored by a UserStore (data_manager)."""

import getpass
import re
from typing import Optional

from ..core.base_io import BaseIO


class AuthIO(BaseIO):
    """Start-up account menu and username / password prompts."""

    USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_]{3,20}$")  # 3-20 letters, digits or _
    MIN_PASSWORD_LENGTH = 8

    def _read_password(self, prompt: str) -> Optional[str]:
        """Like read_line, but hides what is typed. Tests that pass a fake reader use it instead."""
        try:
            return (self._reader or getpass.getpass)(prompt)
        except (EOFError, KeyboardInterrupt):
            print()
            return None

    def get_account_choice(self) -> str:
        """Show the account menu and return '1' (log in), '2' (register) or '3' (quit)."""
        while True:
            print("\n1. Log in\n2. Register\n3. Quit")
            choice = self.read_line("Choose 1-3: ")
            if choice is None:
                return "3"
            choice = choice.strip()
            if choice == "":
                self.show_warning("No option entered. Please type 1, 2 or 3.")
                continue
            if choice in ("1", "2", "3"):
                return choice
            self.show_error("Please enter 1, 2 or 3.")

    def prompt_username(self) -> Optional[str]:
        """Ask for a username until the format is valid. None means cancelled."""
        while True:
            name = self.read_line("Username: ")
            if name is None or name.strip().lower() == "back":
                return None
            name = name.strip()
            if self.USERNAME_PATTERN.match(name):
                return name.lower()  # usernames are not case-sensitive
            self.show_error("Username must be 3-20 letters, numbers or _ (type 'back' to cancel).")

    def prompt_login(self) -> Optional[tuple[str, str]]:
        """Ask for username and password to log in. None means cancelled."""
        username = self.prompt_username()
        if username is None:
            return None
        password = self._read_password("Password: ")
        if password is None:
            return None
        return username, password

    def prompt_registration(self) -> Optional[tuple[str, str]]:
        """Ask for a new username and a password typed twice. None means cancelled."""
        username = self.prompt_username()
        if username is None:
            return None
        while True:
            password = self._read_password(f"Password (at least {self.MIN_PASSWORD_LENGTH} characters): ")
            if password is None:
                return None
            if len(password) < self.MIN_PASSWORD_LENGTH:
                self.show_error(f"Password is too short ({len(password)}/{self.MIN_PASSWORD_LENGTH} characters).")
                continue
            if " " in password:
                self.show_error("Password cannot contain spaces.")
                continue
            again = self._read_password("Confirm password: ")
            if again is None:
                return None
            if again != password:
                self.show_error("Passwords do not match. Please try again.")
                continue
            return username, password

    def show_logged_in(self, username: str, new_account: bool = False):
        if new_account:
            print(f"\nAccount created. Logged in as {username}.")
        else:
            print(f"\nLogged in as {username}.")
