"""Command line front end."""

from typing import Optional

from app import App
from config import AppConfig
from io_manager import ConsoleIO


class CliApp(App):
    def __init__(self, config: Optional[AppConfig] = None, io: Optional[ConsoleIO] = None, **managers):
        super().__init__(config, **managers)
        self._io = io or ConsoleIO()

    def _start(self) -> bool:
        """Load data, cache and saved searches. False if the data could not be loaded."""
        error = self.start()
        if error:
            self._io.show_error(error)
            return False
        for warning in self.warnings:
            self._io.show_warning(warning)
        return True

    def launch(self) -> None:
        """Load search data, then handle new searches, saved searches and quitting."""
        self._config.setup_logging()
        if not self._start():
            return
        info = self.info()
        self._io.show_welcome(tuple(info["window"]), info["record_count"])
        self._io.show_message(f"Saving searches to: {info['storage']}")
        while True:
            choice = self._io.get_menu_choice()
            if choice == "3":
                self._io.show_message("Goodbye.")
                return
            if choice == "2":
                wanted = self._io.prompt_past_filter()
                self._io.show_past_results(self.history(**wanted))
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
        return "done"