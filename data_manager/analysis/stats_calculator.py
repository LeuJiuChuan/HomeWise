import statistics
from collections import Counter
from typing import Optional

from data_manager.analysis.search_result import SearchResult
from data_manager.models.transaction import Transaction


class StatsCalculator:
    """Turns a list of Transactions into a SearchResult."""

    @staticmethod
    def percentile(sorted_values: list[float], pct: float) -> Optional[float]:
        """Linear-interpolated percentile of an already sorted list."""
        if not sorted_values:
            return None
        if len(sorted_values) == 1:
            return sorted_values[0]
        position = (len(sorted_values) - 1) * pct / 100
        lower = int(position)
        upper = min(lower + 1, len(sorted_values) - 1)
        return sorted_values[lower] + (sorted_values[upper] - sorted_values[lower]) * (position - lower)

    @staticmethod
    def most_common(values: list[str]) -> str:
        """Most frequent value; ties are broken alphabetically so results never vary."""
        counts = Counter(values)
        return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[0][0]

    def compute(self, matches: list[Transaction]) -> SearchResult:
        """Summarise a set of matching transactions."""
        count = len(matches)
        if count == 0:
            return SearchResult(0)
        prices = sorted(t.resale_price for t in matches)
        per_sqm = sorted(t.price_per_sqm for t in matches)
        median_price = statistics.median(prices)
        representative = min(
            matches,
            key=lambda t: (abs(t.resale_price - median_price), -t.month_index, t.block, t.street_name),
        )
        return SearchResult(count, {
            "price": {
                "min": round(prices[0]),
                "p25": round(self.percentile(prices, 25)),
                "median": round(median_price),
                "p75": round(self.percentile(prices, 75)),
                "max": round(prices[-1]),
            },
            "price_per_sqm": {
                "p25": round(self.percentile(per_sqm, 25)),
                "median": round(statistics.median(per_sqm)),
                "p75": round(self.percentile(per_sqm, 75)),
            },
            "median_floor_area_sqm": round(statistics.median(t.floor_area_sqm for t in matches), 1),
            "median_lease_years": round(statistics.median(t.lease_months for t in matches) / 12, 1),
            "common_town": self.most_common([t.town for t in matches]),
            "common_flat_type": self.most_common([t.flat_type for t in matches]),
            "common_flat_model": self.most_common([t.flat_model for t in matches]),
            "typical_storey_band": self.most_common([t.storey_range for t in matches]),
            "representative": representative.to_summary(),
        })
