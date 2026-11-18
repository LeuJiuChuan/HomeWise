"""ConsoleIO: the one object main.py talks to.

It inherits every screen from its folder class, so the methods live with the feature they belong to:
    AuthIO    (auth/)    - log in / register
    MenuIO    (menu/)    - welcome banner, main menu
    SearchIO  (search/)  - request, loading line, confirm criteria
    ResultsIO (results/) - full result
    HistoryIO (history/) - past-search filters and list
All of them inherit BaseIO (core/), which holds read_line, choose_option and the show_* helpers.
ConsoleIO also implements the UserInterface interface (core/user_interface.py), which is
what CliApp depends on.
"""

from .auth.auth_io import AuthIO
from .core.user_interface import UserInterface
from .history.history_io import HistoryIO
from .menu.menu_io import MenuIO
from .results.results_io import ResultsIO
from .search.search_io import SearchIO


class ConsoleIO(AuthIO, MenuIO, SearchIO, ResultsIO, HistoryIO, UserInterface):
    """Every print() and input() in the program."""
