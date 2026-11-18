from typing import Optional

from data_manager.models.transaction import Transaction
from data_manager.search.criterion import RangeCriterion


class AreaCriterion(RangeCriterion):
    def __init__(self, low: Optional[float], high: Optional[float]):
        super().__init__("floor_area", low, high)

    def _value(self, transaction: Transaction) -> float:
        return transaction.floor_area_sqm


class PriceCriterion(RangeCriterion):
    def __init__(self, low: Optional[float], high: Optional[float]):
        super().__init__("price", low, high)

    def _value(self, transaction: Transaction) -> float:
        return transaction.resale_price


class LeaseCriterion(RangeCriterion):
    """Minimum remaining lease. The buyer speaks in years; the data is in months."""

    def __init__(self, min_years: float):
        super().__init__("lease", min_years * 12, None)

    def _value(self, transaction: Transaction) -> float:
        return transaction.lease_months
