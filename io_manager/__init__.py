"""I/O Manager: every boundary between the program and the user.

Layer 1 of the pipeline. All print() and input() calls in the project live here.
It formats results but never decides anything about them.

Folder layout:
    auth/        AuthIO            - log in / register screens
    core/        BaseIO            - constants, read_line, show_message / show_warning / show_error
    progress/    ProgressIndicator - animated 'Loading...' line on a background thread
    formatting/  Formatter         - money, criteria lines, criteria summary (no printing)
    menu/        MenuIO            - welcome banner, main menu
    search/      SearchIO          - buyer's request, loading line, confirm criteria
    results/     ResultsIO         - full search result
    history/     HistoryIO         - past-search filters and list
    console_io.py ConsoleIO        - combines all of the above; what main.py uses
"""

from .auth.auth_io import AuthIO
from .console_io import ConsoleIO
from .core.base_io import BaseIO
from .formatting.formatter import Formatter
from .history.history_io import HistoryIO
from .menu.menu_io import MenuIO
from .progress.progress_indicator import ProgressIndicator
from .results.results_io import ResultsIO
from .search.search_io import SearchIO


# ---------------------------------------------------------------------------
# Module-level interface: main.py and the tests call io_manager.<function>(),
# so these forward to one shared ConsoleIO instance.
# ---------------------------------------------------------------------------

_console = ConsoleIO()

MIN_QUERY_LENGTH = ConsoleIO.MIN_QUERY_LENGTH
LINE = ConsoleIO.LINE
DISCLAIMER = ConsoleIO.DISCLAIMER

ai_progress = _console.ai_progress
read_line = _console.read_line
show_message = _console.show_message
show_warning = _console.show_warning
show_error = _console.show_error
show_welcome = _console.show_welcome
get_menu_choice = _console.get_menu_choice
prompt_query = _console.prompt_query
confirm_criteria = _console.confirm_criteria
show_result = _console.show_result
prompt_past_filter = _console.prompt_past_filter
show_past_results = _console.show_past_results

format_money = Formatter.money
format_criteria_lines = Formatter.criteria_lines
summarise_criteria = Formatter.criteria_summary
