from typing import Optional

from data_manager.models.transaction import Transaction
from data_manager.search.criterion import Criterion
from data_manager.search.membership_criteria import FlatTypeCriterion, TownCriterion
from data_manager.search.range_criteria import AreaCriterion, LeaseCriterion, PriceCriterion
from data_manager.search.storey_criterion import StoreyCriterion


class SearchCriteria:
    """The buyer's validated criteria, made of Criterion objects (composition).

    Built from the dict that logic_manager returns, and still gives that dict back
    with to_dict(), so ai_manager / io_manager / the saved results do not change.
    """

    def __init__(self, raw: dict):
        self._raw = dict(raw)
        self._criteria = self._build(raw)

    @staticmethod
    def _build(raw: dict) -> list[Criterion]:
        """Create one Criterion per filter the buyer actually set."""
        built: list[Criterion] = []
        if raw.get("towns"):
            built.append(TownCriterion(raw["towns"]))
        if raw.get("flat_types"):
            built.append(FlatTypeCriterion(raw["flat_types"]))
        if raw.get("min_storey") is not None or raw.get("max_storey") is not None:
            built.append(StoreyCriterion(raw.get("min_storey"), raw.get("max_storey")))
        if raw.get("min_area") is not None or raw.get("max_area") is not None:
            built.append(AreaCriterion(raw.get("min_area"), raw.get("max_area")))
        if raw.get("min_lease_years") is not None:
            built.append(LeaseCriterion(raw["min_lease_years"]))
        if raw.get("min_price") is not None or raw.get("max_price") is not None:
            built.append(PriceCriterion(raw.get("min_price"), raw.get("max_price")))
        return built

    @property
    def firm(self) -> list[str]:
        """Criteria the buyer said must not be relaxed."""
        return list(self._raw.get("firm", []))

    def matches(self, transaction: Transaction, skip: Optional[str] = None) -> bool:
        """True if the transaction passes every criterion except the one named in skip."""
        return all(c.matches(transaction) for c in self._criteria if c.name != skip)

    def to_dict(self) -> dict:
        return dict(self._raw)
