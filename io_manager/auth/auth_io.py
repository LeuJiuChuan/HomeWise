"""AuthIO: log in / register / account settings screens.

Only collects input and checks its *format*, so mistakes are caught straight away.
The rules come from AccountRules (logic_manager), the same object the server uses,
so the CLI, the website and the server can never disagree. Whether a password is
correct is decided by AuthService, and accounts are stored by a UserStore.
"""

import getpass
from typing import Optional

from logic_manager.auth.account_rules import AccountRules

from ..core.base_io import BaseIO


class AuthIO(BaseIO):
    """Account menus and username / password prompts."""

    _rules = AccountRules()  # shared, read-only rule definitions

    def _read_password(self, prompt: str) -> Optional[str]:
        """Like read_line, but hides what is typed. Tests that pass a fake reader use it instead."""
        try:
            return (self._reader or getpass.getpass)(prompt)
        except (EOFError, KeyboardInterrupt):
            print()
            return None

    # ------------------------------------------------------------ menus ---

    def get_account_choice(self) -> str:
        """Account menu before the main menu: '1' log in, '2' register, '3' quit."""
        return self.choose_option(["Log in", "Register", "Quit"])

    def get_account_settings_choice(self) -> str:
        """'1' change password, '2' delete account, '3' back to the main menu."""
        return self.choose_option(["Change password", "Delete account", "Back"])

    # ------------------------------------------------------------ prompts ---

    def prompt_username(self, show_rules: bool = False) -> Optional[str]:
        """Ask for a username until the format is valid. None means cancelled."""
        if show_rules:
            print(f"Username rules: {self._rules.username_rule} Not case-sensitive.")
        while True:
            name = self.read_line("Username: ")
            if name is None or name.strip().lower() == "back":
                return None
            name = name.strip()
            problem = self._rules.username_problem(name)
            if problem is None:
                return name.lower()  # usernames are not case-sensitive
            self.show_error(problem + " Type 'back' to cancel.")

    def _prompt_new_password(self, label: str = "Password") -> Optional[str]:
        """Ask for a new password twice until it follows the rules and both match."""
        while True:
            password = self._read_password(f"{label} ({self._rules.password_rule.rstrip('.')}): ")
            if password is None:
                return None
            problem = self._rules.password_problem(password)
            if problem:
                self.show_error(problem)
                continue
            again = self._read_password(f"Confirm {label.lower()}: ")
            if again is None:
                return None
            if again != password:
                self.show_error("Passwords do not match. Please try again.")
                continue
            return password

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
        username = self.prompt_username(show_rules=True)
        if username is None:
            return None
        password = self._prompt_new_password()
        if password is None:
            return None
        return username, password

    def prompt_password_change(self) -> Optional[tuple[str, str]]:
        """(current password, new password), or None if cancelled."""
        current = self._read_password("Current password: ")
        if current is None:
            return None
        new = self._prompt_new_password("New password")
        if new is None:
            return None
        return current, new

    def confirm_account_deletion(self) -> Optional[str]:
        """Make sure the user means it, then ask for their password. None means cancelled."""
        print("\nThis permanently deletes your account and all your saved searches.")
        answer = self.read_line("Type DELETE to confirm (anything else cancels): ")
        if answer is None or answer.strip() != "DELETE":
            self.show_message("Account not deleted.")
            return None
        return self._read_password("Password: ")

    def show_logged_in(self, username: str, new_account: bool = False):
        if new_account:
            print(f"\nAccount created. Logged in as {username}.")
        else:
            print(f"\nLogged in as {username}.")
