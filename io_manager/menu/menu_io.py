"""MenuIO: welcome banner and the main menu (1 New search, 2 View past searches, 3 Quit)."""

from ..core.base_io import BaseIO


class MenuIO(BaseIO):
    """Start-up banner and menu choice."""

    def show_welcome(self, window: tuple[str, str], record_count: int):
        print(self.LINE)
        print("AI HDB Resale Price Advisor")
        print(f"Based on {record_count:,} resale transactions from {window[0]} to {window[1]}.")
        print(self.DISCLAIMER)
        print(self.LINE)

    def get_menu_choice(self) -> str:
        """Show the main menu and return '1', '2' or '3' (quit on end of input)."""
        while True:
            print("\n1. New search\n2. View past searches\n3. Quit")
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
