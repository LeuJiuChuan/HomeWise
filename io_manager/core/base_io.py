"""BaseIO: constants plus safe input and the three message styles (plain, [!] warning, [x] error).

Every other I/O class inherits from this, so they all share read_line and the show_* helpers.
"""

from typing import Callable, Optional


class BaseIO:
    """Shared basics for all terminal input and output."""

    MIN_QUERY_LENGTH = 40  # minimum length of query
    LINE = "-" * 64
    DISCLAIMER = ("These are completed sales (indicative only), not current listings. "
                  "This is a reference for setting expectations, not a valuation or financial advice.")

    def __init__(self, reader: Optional[Callable[[str], str]] = None):
        # tests can pass a fake input function; None means look up input() at call time,
        # so tests that patch builtins.input still work
        self._reader = reader

    def read_line(self, prompt: str) -> Optional[str]:
        """Read one line of input; returns None on Ctrl+C or end of input so it does not crash."""
        try:
            return (self._reader or input)(prompt)
        except (EOFError, KeyboardInterrupt):
            print()
            return None

    def show_message(self, text: str):
        print(text)

    def show_warning(self, text: str):
        """A warning that does not stop the program."""
        print(f"[!] {text}")

    def show_error(self, text: str):
        print(f"[x] {text}")

    def choose_option(self, options: list[str]) -> str:
        """Show a numbered menu and return the chosen number as text ('1'..'n').
        Empty input gets a warning, anything else invalid gets an error, and it asks again.
        Ctrl+C / end of input picks the last option (quit or back). Every menu uses this,
        so adding an option means adding one word to a list (Open/Closed)."""
        numbers = [str(number) for number in range(1, len(options) + 1)]
        listed = ", ".join(numbers[:-1]) + " or " + numbers[-1]
        while True:
            print("\n" + "\n".join(f"{number}. {option}" for number, option in zip(numbers, options)))
            choice = self.read_line(f"Choose 1-{numbers[-1]}: ")
            if choice is None:
                return numbers[-1]
            choice = choice.strip()
            if choice == "":
                self.show_warning(f"No option entered. Please type {listed}.")
                continue
            if choice in numbers:
                return choice
            self.show_error(f"Please enter {listed}.")
