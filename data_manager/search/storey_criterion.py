from typing import Optional

from data_manager.models.transaction import Transaction
from data_manager.search.criterion import Criterion


class StoreyCriterion(Criterion):
    """Passes when the flat's storey band overlaps the wanted storeys."""

    def __init__(self, low: Optional[float], high: Optional[float]):
        super().__init__("storey")
        self._low = low
        self._high = high

    def matches(self, transaction: Transaction) -> bool:
        if self._low is not None and transaction.storey_high < self._low:
            return False
        if self._high is not None and transaction.storey_low > self._high:
            return False
        return True
