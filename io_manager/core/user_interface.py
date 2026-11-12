"""UserInterface: the contract every front end's input/output class must meet.

CliApp only depends on this interface, not on ConsoleIO itself, so another
implementation (for example a GUI, or a scripted one for tests) could be passed in
without changing CliApp (Liskov Substitution / Open-Closed).
"""

from abc import ABC, abstractmethod
from typing import Optional


class UserInterface(ABC):
    """Everything the app needs to ask the user or show them."""

    # ---- messages ----
    @abstractmethod
    def show_message(self, text: str) -> None: ...

    @abstractmethod
    def show_warning(self, text: str) -> None: ...

    @abstractmethod
    def show_error(self, text: str) -> None: ...

    # ---- start-up and menu ----
    @abstractmethod
    def show_welcome(self, window: tuple[str, str], record_count: int) -> None: ...

    @abstractmethod
    def get_menu_choice(self) -> str:
        """'1' new search, '2' past searches, '3' account settings, '4' quit."""

    # ---- accounts ----
    @abstractmethod
    def get_account_choice(self) -> str:
        """'1' log in, '2' register, '3' quit."""

    @abstractmethod
    def prompt_login(self) -> Optional[tuple[str, str]]: ...

    @abstractmethod
    def prompt_registration(self) -> Optional[tuple[str, str]]: ...

    @abstractmethod
    def show_logged_in(self, username: str, new_account: bool = False) -> None: ...

    @abstractmethod
    def get_account_settings_choice(self) -> str:
        """'1' change password, '2' delete account, '3' back."""

    @abstractmethod
    def prompt_password_change(self) -> Optional[tuple[str, str]]:
        """(current password, new password), or None if cancelled."""

    @abstractmethod
    def confirm_account_deletion(self) -> Optional[str]:
        """The password, once the user has confirmed; None if cancelled."""

    # ---- searching ----
    @abstractmethod
    def ai_progress(self, interval: float = 0.4):
        """Context manager that shows progress while the AI works; yields an attempt callback."""

    @abstractmethod
    def prompt_query(self) -> Optional[str]: ...

    @abstractmethod
    def confirm_criteria(self, criteria: dict) -> bool: ...

    @abstractmethod
    def show_result(self, result: dict, window: tuple[str, str]) -> None: ...

    # ---- past searches ----
    @abstractmethod
    def prompt_past_filter(self) -> dict: ...

    @abstractmethod
    def show_past_results(self, entries: list[dict]) -> None: ...
