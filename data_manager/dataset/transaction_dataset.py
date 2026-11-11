from typing import Optional

from data_manager.models.transaction import Transaction
from data_manager.search.search_criteria import SearchCriteria


class TransactionDataset:
    """A collection of Transactions (aggregation: the Transactions exist on their own)."""

    def __init__(self, transactions: list[Transaction]):
        self._transactions = list(transactions)

    def __len__(self) -> int:
        return len(self._transactions)

    def is_empty(self) -> bool:
        return not self._transactions

    def recent(self, months: int = 12) -> "TransactionDataset":
        """Keep transactions from the latest `months` months in the data (not today's date)."""
        if not self._transactions:
            return TransactionDataset([])
        latest = max(t.month_index for t in self._transactions)
        return TransactionDataset([t for t in self._transactions if t.month_index > latest - months])

    def month_range(self) -> tuple[str, str]:
        """Return the (earliest, latest) 'YYYY-MM' month present."""
        months = [t.month for t in self._transactions]
        return min(months), max(months)

    def vocabulary(self) -> dict:
        """List the towns, flat types and storey bands that exist in the data."""
        return {
            "towns": sorted({t.town for t in self._transactions}),
            "flat_types": sorted({t.flat_type for t in self._transactions}),
            "storey_bands": sorted({t.storey_range for t in self._transactions}),
        }

    def filter(self, criteria: SearchCriteria, skip: Optional[str] = None) -> list[Transaction]:
        """Return the transactions that satisfy the criteria (optionally ignoring one)."""
        return [t for t in self._transactions if criteria.matches(t, skip)]
