from data_manager.models.transaction import Transaction
from data_manager.search.criterion import MembershipCriterion


class TownCriterion(MembershipCriterion):
    def __init__(self, towns: list[str]):
        super().__init__("town", towns)

    def _value(self, transaction: Transaction) -> str:
        return transaction.town


class FlatTypeCriterion(MembershipCriterion):
    def __init__(self, flat_types: list[str]):
        super().__init__("flat_type", flat_types)

    def _value(self, transaction: Transaction) -> str:
        return transaction.flat_type
