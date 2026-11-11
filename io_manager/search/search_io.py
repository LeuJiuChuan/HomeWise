"""SearchIO: everything the user sees and types during a new search, before the result.

    ai_progress      - loading animation while the AI works
    prompt_query     - the buyer's request (40+ characters, 'back' to cancel)
    confirm_criteria - show the parsed criteria and ask y/n
"""

import contextlib
import sys
from typing import Optional

from ..core.base_io import BaseIO
from ..formatting.formatter import Formatter
from ..progress.progress_indicator import ProgressIndicator


class SearchIO(BaseIO):
    """Input and confirmation for a new search."""

    @contextlib.contextmanager
    def ai_progress(self, interval: float = 0.4):
        """Yield an attempt callback and animate until the AI operation finishes."""
        indicator = ProgressIndicator(sys.stdout, interval)
        try:
            yield indicator.show_attempt
        finally:
            indicator.finish()

    def prompt_query(self) -> Optional[str]:
        """Ask for the buyer's request; reject short input and re-prompt. None means cancelled."""
        print("\nDescribe what you are looking for in your own words. Helpful details: town, flat type,")
        print("storey, floor area (sqm), minimum remaining lease and price. Type 'back' to cancel.")
        while True:
            text = self.read_line("> ")
            if text is None or text.strip().lower() in ("back", "q"):
                return None
            text = " ".join(text.split())  # drops all extra spaces
            if len(text) >= self.MIN_QUERY_LENGTH:
                return text
            self.show_error(f"Please give more detail ({len(text)}/{self.MIN_QUERY_LENGTH} characters).")

    def confirm_criteria(self, criteria: dict) -> bool:
        """Echo the parsed criteria and ask the buyer to confirm before searching."""
        print("\nI understood your request as:")
        for line in Formatter.criteria_lines(criteria):
            print("  - " + line)
        if criteria.get("unresolved"):
            print("  Not understood: " + "; ".join(criteria["unresolved"]))
        while True:
            answer = self.read_line("Search with these criteria? [y/n]: ")
            if answer is None or answer.strip().lower() in ("n", "no"):
                return False
            if answer.strip().lower() in ("y", "yes"):
                return True
            self.show_error("Please answer y or n.")
