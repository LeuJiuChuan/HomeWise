"""HistoryIO: asks for past-search filters and lists the saved searches."""

from ..core.base_io import BaseIO
from ..formatting.formatter import Formatter


class HistoryIO(BaseIO):
    """Past searches: filters and list."""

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
