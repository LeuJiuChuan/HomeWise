"""Command line front end."""

from typing import Optional

from app import App
from config import AppConfig
from data_manager import StorageError
from io_manager import ConsoleIO, UserInterface


class CliApp(App):
    def __init__(self, config: Optional[AppConfig] = None, io: Optional[UserInterface] = None, **managers):
        # any UserInterface works; ConsoleIO is the terminal one
        super().__init__(config, **managers)
        self._io = io or ConsoleIO()

    def _start(self) -> bool:
        """Load the data and connect to Supabase. False if the data could not be loaded."""
        error = self.start()
        if error:
            self._io.show_error(error)
            return False
        for warning in self.warnings:
            self._io.show_warning(warning)
        return True

    def _sign_in(self) -> bool:
        """Account menu: log in or register. True once a user is signed in, False to quit."""
        while True:
            choice = self._io.get_account_choice()
            if choice == "3":
                return False
            details = self._io.prompt_login() if choice == "1" else self._io.prompt_registration()
            if details is None:
                continue  # cancelled, back to the account menu
            username, password = details
            if choice == "1":
                user, error = self.auth.login(username, password)
            else:
                user, error = self.auth.register(username, password)
            if error:
                self._io.show_error(error)
                continue
            self.current_user = user.username
            self._io.show_logged_in(user.username, new_account=(choice == "2"))
            return True

    def _account_settings(self) -> bool:
        """Change password or delete the account. False if the account was deleted (signed out)."""
        while True:
            choice = self._io.get_account_settings_choice()
            if choice == "3":
                return True
            if choice == "1":
                details = self._io.prompt_password_change()
                if details is None:
                    continue
                error = self.change_password(self.current_user, *details)
                if error:
                    self._io.show_error(error)
                else:
                    self._io.show_message("Password changed.")
                continue
            password = self._io.confirm_account_deletion()
            if password is None:
                continue
            error = self.delete_account(self.current_user, password)
            if error:
                self._io.show_error(error)
                continue
            self._io.show_message("Your account and its saved searches have been deleted.")
            return False

    def launch(self) -> None:
        """Load search data, then handle new searches, saved searches and quitting."""
        self._config.setup_logging()
        if not self._start():
            return
        info = self.info()
        self._io.show_welcome(tuple(info["window"]), info["record_count"])
        self._io.show_message(f"Saving searches to: {info['storage']}")
        if not self._sign_in():
            self._io.show_message("Goodbye.")
            return
        while True:
            choice = self._io.get_menu_choice()
            if choice == "4":
                self._io.show_message("Goodbye.")
                return
            if choice == "3":
                if not self._account_settings():  # account deleted: back to log in / register
                    if not self._sign_in():
                        self._io.show_message("Goodbye.")
                        return
                continue
            if choice == "2":
                wanted = self._io.prompt_past_filter()
                try:
                    self._io.show_past_results(self.history(**wanted))
                except StorageError as error:
                    self._io.show_error(str(error))
                continue
            status = "retry"
            while status == "retry":
                query = self._io.prompt_query()
                if query is None:
                    break
                status = self.run_search(query)

    def run_search(self, query: str) -> str:
        """Run one confirmed search; returns 'retry' or 'done'."""
        with self._io.ai_progress() as on_attempt:
            parsed = self.parse(query, on_attempt=on_attempt)
        if "error" in parsed:
            self._io.show_error(parsed["error"])
            return "retry"

        criteria = parsed["criteria"]
        for note in parsed["notes"]:
            self._io.show_warning(note)
        if not self._io.confirm_criteria(criteria):
            return "retry"

        with self._io.ai_progress() as on_attempt:
            response = self.search(query, criteria, on_attempt=on_attempt)
        for warning in response["warnings"]:
            self._io.show_warning(warning)
        info = self.info()
        self._io.show_result(response["entry"]["result"], tuple(info["window"]))
        if "save_error" in response:  # after the result, so it is the last thing the user sees
            self._io.show_error(response["save_error"])
        return "done"