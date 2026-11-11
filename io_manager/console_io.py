"""ConsoleIO: the one object main.py talks to.

It inherits every screen from its folder class, so the methods live with the feature they belong to:
    MenuIO    (menu/)    - welcome banner, main menu
    SearchIO  (search/)  - request, loading line, confirm criteria
    ResultsIO (results/) - full result
    HistoryIO (history/) - past-search filters and list
All of them inherit BaseIO (core/), which holds read_line and the show_* helpers.
"""

from .history.history_io import HistoryIO
from .menu.menu_io import MenuIO
from .results.results_io import ResultsIO
from .search.search_io import SearchIO


class ConsoleIO(MenuIO, SearchIO, ResultsIO, HistoryIO):
    """Every print() and input() in the program."""
