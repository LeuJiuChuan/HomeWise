"""I/O Manager: every boundary between the program and the user.

Layer 1 of the pipeline. All print() and input() calls in the project live here.
It formats results but never decides anything about them.

Folder layout:
    auth/        AuthIO            - log in / register / account settings screens
    core/        BaseIO            - constants, read_line, choose_option, show_message / show_warning / show_error
                 UserInterface     - abstract interface (ABC) that ConsoleIO implements; CliApp depends on it
    progress/    ProgressIndicator - animated 'Loading...' line on a background thread
    formatting/  Formatter         - money, criteria lines, criteria summary (no printing)
    menu/        MenuIO            - welcome banner, main menu
    search/      SearchIO          - buyer's request, loading line, confirm criteria
    results/     ResultsIO         - full search result
    history/     HistoryIO         - past-search filters and list
    console_io.py ConsoleIO        - combines all of the above; what CliApp uses

Use it by creating an object: `io = ConsoleIO()` then `io.get_menu_choice()` etc.
"""

from .auth.auth_io import AuthIO
from .console_io import ConsoleIO
from .core.base_io import BaseIO
from .core.user_interface import UserInterface
from .formatting.formatter import Formatter
from .history.history_io import HistoryIO
from .menu.menu_io import MenuIO
from .progress.progress_indicator import ProgressIndicator
from .results.results_io import ResultsIO
from .search.search_io import SearchIO
