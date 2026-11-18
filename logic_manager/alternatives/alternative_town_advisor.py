"""AlternativeTownAdvisor: turns "what's wrong" into "what you could do".

When the result is "Budget unrealistic" or "No matches", other towns with the same
flat type, size and lease are searched (by data_manager). This class decides:
    1. whether to look for alternatives at all          -> needs_alternatives
    2. what to search for in each other town             -> searches
    3. which towns are worth suggesting, and in what order -> pick

No data access here: data_manager runs the searches and hands back the counts.
"""

from typing import Optional

from ..settings import MAX_ALTERNATIVE_TOWNS, THIN_EVIDENCE_COUNT


class AlternativeTownAdvisor:
    """Decides when to suggest other towns, what to search, and which towns qualify."""

    TRIGGER_LABELS = ("Budget unrealistic", "No matches")

    # What stays the same in the other towns: flat type, size, lease and the budget.
    # Town is swapped; storey is dropped so a floor preference doesn't hide a good town.
    KEPT_FIELDS = ("flat_types", "min_area", "max_area", "min_lease_years", "min_price", "max_price")

    def __init__(self, max_towns: int = MAX_ALTERNATIVE_TOWNS,
                 min_sales: int = THIN_EVIDENCE_COUNT):
        self._max_towns = max_towns
        self._min_sales = min_sales

    # ----------------------------------------------------------- trigger ---

    def needs_alternatives(self, label: str) -> bool:
        """True when the buyer's own search has fallen short and other towns should be tried."""
        return label in self.TRIGGER_LABELS

    # ---------------------------------------------------------- searches ---

    def searches(self, criteria: dict, all_towns) -> dict[str, dict]:
        """{town: criteria to search in that town} for every town the buyer did not ask for.

        `criteria` is the validated dict from validate_criteria; `all_towns` is the dataset's
        list of towns. The order of `all_towns` is kept, so results are repeatable.
        """
        asked = set(criteria.get("towns", []))
        return {town: self._criteria_for_town(criteria, town)
                for town in all_towns if town not in asked}

    def _criteria_for_town(self, criteria: dict, town: str) -> dict:
        """The buyer's criteria with the town swapped and storey dropped."""
        kept = {field: criteria.get(field) for field in self.KEPT_FIELDS}
        kept["flat_types"] = list(kept["flat_types"] or [])
        kept["towns"] = [town]
        kept["min_storey"] = None
        kept["max_storey"] = None
        kept["unresolved"] = []
        kept["firm"] = []
        return kept

    # -------------------------------------------------------------- pick ---

    def pick(self, candidates: list[dict], criteria: dict) -> list[dict]:
        """The few towns worth suggesting, best first.

        Each candidate is {"town", "count", "median_price"} from searching that town.
        A town qualifies when it has enough sales (5+) and its median price is within
        the budget. Most sales first (strongest evidence), then the cheaper town.
        """
        budget = criteria.get("max_price")
        qualifying = [c for c in candidates if self._qualifies(c, budget)]
        qualifying.sort(key=lambda c: (-c["count"], c["median_price"], c["town"]))
        return [{"town": c["town"], "match_count": c["count"], "median_price": c["median_price"]}
                for c in qualifying[:self._max_towns]]

    # -------------------------------------------------------------- note ---

    @staticmethod
    def note(alternatives: list[dict]) -> Optional[str]:
        """One line for the buyer listing the picked towns, or None if there are none."""
        if not alternatives:
            return None
        towns = "; ".join(f"{a['town'].title()} ({a['match_count']} sales, median ${a['median_price']:,.0f})"
                          for a in alternatives)
        return f"Other towns to consider (same flat type, size and lease, within budget): {towns}."

    def _qualifies(self, candidate: dict, budget: Optional[float]) -> bool:
        """Enough sales, and a median price within the budget (if the buyer gave one)."""
        if candidate.get("count", 0) < self._min_sales or candidate.get("median_price") is None:
            return False
        return budget is None or candidate["median_price"] <= budget
