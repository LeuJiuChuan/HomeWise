"""MenuIO: welcome banner and the main menu (1 New search, 2 View past searches, 3 Account settings, 4 Quit)."""

from ..core.base_io import BaseIO


class MenuIO(BaseIO):
    """Start-up banner and menu choice."""

    def show_welcome(self, window: tuple[str, str], record_count: int):
        print(self.LINE)
        print("AI HDB Resale Price Advisor")
        print(f"Based on {record_count:,} resale transactions from {window[0]} to {window[1]}.")
        print(self.DISCLAIMER)
        print(self.LINE)

    MAIN_MENU = ["New search", "View past searches", "Account settings", "Quit"]

    def get_menu_choice(self) -> str:
        """Show the main menu and return '1'-'4' (quit, '4', on end of input)."""
        return self.choose_option(self.MAIN_MENU)
