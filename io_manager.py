"""I/O Manager: every boundary between the program and the user.

Layer 1 of the pipeline. All print() and input() calls in the project live here.
It formats results but never decides anything about them.

Part 2 (OOP) version. Classes:
    ProgressIndicator - the animated "Loading..." line, run on a background thread
    Formatter         - turns numbers and criteria into display text (no printing)
    ConsoleIO         - every print() and input(); what main.py calls
"""

import contextlib
import sys
import threading
from typing import Callable, Optional
from unittest import result


class ProgressIndicator:
    """Animated 'Loading...' / 'Retrying(1)...' line while the AI works.

    Starts on the first real attempt so cached responses need no loading line.
    Redirected output gets one plain line per attempt instead of animation.
    """

    def __init__(self, stream=None, interval: float = 0.4):
        self._stream = stream or sys.stdout
        self._interval = interval
        self._animated = self._stream.isatty()
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._label = ""
        self._dots = 1
        self._width = 0
        self._worker: Optional[threading.Thread] = None

    def _render(self):
        text = self._label + "." * self._dots
        self._width = max(self._width, len(text))
        print("\r" + text.ljust(self._width), end="", flush=True, file=self._stream)

    def _animate(self):
        while not self._stop.wait(self._interval):
            with self._lock:
                self._dots = self._dots % 3 + 1
                self._render()

    def show_attempt(self, attempt: int):
        """Called by the AI manager before each attempt (1 = first try)."""
        label = "Loading" if attempt == 1 else f"Retrying({attempt - 1})"
        if not self._animated:
            print(label + "...", flush=True, file=self._stream)
            return
        with self._lock:
            self._label = label
            self._dots = 1
            self._render()
        if self._worker is None:
            self._worker = threading.Thread(target=self._animate, name="ai-progress", daemon=True)
            self._worker.start()

    def finish(self):
        """Stop the thread and clear the line."""
        self._stop.set()
        if self._worker is not None:
            self._worker.join()
            print("\r" + " " * self._width + "\r", end="", flush=True, file=self._stream)


class Formatter:
    """Display text helpers. Static, because they need no state."""

    @staticmethod
    def money(value) -> str:
        """Format number in Singapore dollars, e.g. $350,000"""
        if value is None:
            return "n/a"
        return f"${value:,.0f}"  # 0 decimal

    @staticmethod
    def _bound(value) -> str:
        """'any' for a missing end of a range; :g removes unnecessary decimals, e.g. 7.0 -> 7"""
        return "any" if value is None else f"{value:g}"

    @staticmethod
    def criteria_lines(criteria: dict) -> list[str]:
        """Describe the parsed criteria as readable lines, marking firm requirements."""
        firm = criteria.get("firm", [])

        def tag(name):
            return " (firm)" if name in firm else " (preference)"

        lines = []
        if criteria.get("towns"):
            lines.append("Town: " + ", ".join(criteria["towns"]) + tag("town"))
        if criteria.get("flat_types"):
            lines.append("Flat type: " + ", ".join(criteria["flat_types"]) + tag("flat_type"))
        if criteria.get("min_storey") is not None or criteria.get("max_storey") is not None:
            low, high = criteria.get("min_storey"), criteria.get("max_storey")
            lines.append(f"Storey: {Formatter._bound(low)} to {Formatter._bound(high)}" + tag("storey"))
        if criteria.get("min_area") is not None or criteria.get("max_area") is not None:
            low, high = criteria.get("min_area"), criteria.get("max_area")
            lines.append(f"Floor area (sqm): {Formatter._bound(low)} to {Formatter._bound(high)}" + tag("floor_area"))
        if criteria.get("min_lease_years") is not None:
            lines.append(f"Remaining lease: at least {criteria['min_lease_years']:g} years" + tag("lease"))
        if criteria.get("min_price") is not None or criteria.get("max_price") is not None:
            low, high = criteria.get("min_price"), criteria.get("max_price")
            lines.append(f"Price: {Formatter.money(low) if low is not None else 'any'}"
                         f" to {Formatter.money(high) if high is not None else 'any'}" + tag("price"))
        return lines

    @staticmethod
    def criteria_summary(criteria: dict) -> str:
        """One-line summary of the parsed criteria, for the past-searches list."""
        parts = []
        if criteria.get("towns"):
            parts.append(", ".join(criteria["towns"]))
        if criteria.get("flat_types"):
            parts.append(", ".join(criteria["flat_types"]))
        if criteria.get("min_storey") is not None or criteria.get("max_storey") is not None:
            low, high = criteria.get("min_storey"), criteria.get("max_storey")
            parts.append(f"storey {Formatter._bound(low)}-{Formatter._bound(high)}")
        if criteria.get("min_area") is not None:
            parts.append(f"min {criteria['min_area']:g} sqm")
        if criteria.get("min_lease_years") is not None:
            parts.append(f"lease {criteria['min_lease_years']:g}+ yrs")
        if criteria.get("min_price") is not None or criteria.get("max_price") is not None:
            low, high = criteria.get("min_price"), criteria.get("max_price")
            parts.append(f"{Formatter.money(low) if low is not None else 'any'} to "
                         f"{Formatter.money(high) if high is not None else 'any'}")
        return " | ".join(parts)


class ConsoleIO:
    """Every print() and input() in the program."""

    MIN_QUERY_LENGTH = 40  # minimum length of query
    LINE = "-" * 64
    DISCLAIMER = ("These are completed sales (indicative only), not current listings. "
                  "This is a reference for setting expectations, not a valuation or financial advice.")

    def __init__(self, reader: Optional[Callable[[str], str]] = None):
        # tests can pass a fake input function; None means look up input() at call time,
        # so tests that patch builtins.input still work
        self._reader = reader

    # ----------------------------------------------------------- basics ---

    @contextlib.contextmanager
    def ai_progress(self, interval: float = 0.4):
        """Yield an attempt callback and animate until the AI operation finishes."""
        indicator = ProgressIndicator(sys.stdout, interval)
        try:
            yield indicator.show_attempt
        finally:
            indicator.finish()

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

    # ------------------------------------------------------------- menus ---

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

    # ----------------------------------------------------------- results ---

    def show_result(self, result: dict, window: tuple[str, str]):
        """Print the full assessment for one search."""
        money = Formatter.money
        print("\n" + self.LINE)
        print(f"Outcome: {result['label']}   (confidence {result['confidence']:.2f})")
        print(f"Flats matched: {result['match_count']} sales, {window[0]} to {window[1]}")
        print(self.LINE)

        price = result["price_range"]
        if price:
            # p25 to p75 is the middle half of prices, so outliers are left out
            print(f"Price range: {money(price['p25'])} to {money(price['p75'])} "
                  f"(middle half), median {money(price['median'])}")
            print(f"Full range: {money(price['min'])} to {money(price['max'])}; "
                  f"per sqm {money(price['per_sqm_p25'])} to {money(price['per_sqm_p75'])}")
        elif result["match_count"] > 0:
            print("Price range withheld: too few matching sales to be a reliable benchmark.")

        profile = result["profile"]
        if profile:
            print(f"\nTypical flat: {profile['common_flat_type']} {profile['common_flat_model']} in {profile['common_town']}, "
                  f"{profile['median_floor_area_sqm']:g} sqm, {profile['median_lease_years']:g} years lease left, "
                  f"storey {profile['typical_storey_band']}")
            sale = profile["representative"]
            print(f"Representative sale: Blk {sale['block']} {sale['street_name']}, {sale['storey_range']}, "
                  f"{sale['floor_area_sqm']:g} sqm, {sale['remaining_lease']}, "
                  f"{money(sale['resale_price'])} ({sale['month']})")
            if profile["summary"]:
                print(profile["summary"])
            comparables = result.get("comparables") or []           # NEW
            if comparables:                                          # NEW
                print("\nRecent comparable sales (newest first):")   # NEW
                for sale in comparables:                             # NEW
                    print(f"  - {sale['month']}: Blk {sale['block']} {sale['street_name']}, "
                          f"{sale['storey_range']}, {sale['floor_area_sqm']:g} sqm, "
                          f"{sale['remaining_lease']}, {money(sale['resale_price'])}")   # NEW
            listings = result.get("listings") or []
            if listings:
                print("\nSimilar flats currently for sale:")
                for number, url in enumerate(listings, start=1):
                    print(f"  {number}. {url or 'No similar listing found'}")
                    
        binding = result["binding_constraint"]
        if binding:
            print(f"\nLimiting requirement: {binding['criterion']}")
            print(binding["explanation"])
            if binding["matches_if_relaxed"] is not None:
                print(f"Dropping it alone would give {binding['matches_if_relaxed']} matching sales.")

        if result["shortfall"]:
            print(f"Budget shortfall: about {money(result['shortfall'])} below typical prices for the rest of your criteria.")

        if result["relaxation_triggered"] and result["relaxation"]:
            print("\nMatches if each requirement were dropped on its own:")
            for item in result["relaxation"]:
                print(f"  - {item['criterion']}: {item['matches_if_relaxed']}")

        for heading, key in (("Pros", "pros"), ("Trade-offs", "cons")):
            if result[key]:
                print(f"\n{heading}:")
                for item in result[key]:
                    print(f"  - {item['point']} [{item['figure']}]")

        if result["reasoning"]:
            print("\n" + result["reasoning"])

        for text in result["flags"] + result["caveats"]:
            print(f"\nNote: {text}")

        print("\n" + self.DISCLAIMER)

    def prompt_past_filter(self) -> dict:
        """Ask which past searches to show. Blank answers mean 'any'."""
        town = self.read_line("Filter by town (Enter for any): ") or ""
        flat_type = self.read_line("Filter by flat type, e.g. 4 ROOM (Enter for any): ") or ""
        return {"town": town.strip(), "flat_type": flat_type.strip()}

    def show_past_results(self, entries: list[dict]):
        """List saved searches, one block each."""
        if not entries:
            print("No saved searches match.")
            return
        for number, entry in enumerate(entries, start=1):
            result = entry["result"]
            median = result["price_range"]["median"] if result.get("price_range") else None
            heading = Formatter.criteria_summary(entry.get("criteria", {})) or entry["query"][:90]
            print(f"\n{number}. {heading}")
            print(f"   {result['label']} | {result['match_count']} matches | median {Formatter.money(median)} "
                  f"| confidence {result['confidence']:.2f}")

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
