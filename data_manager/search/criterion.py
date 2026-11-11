from abc import ABC, abstractmethod
from typing import Optional

from data_manager.models.transaction import Transaction


class Criterion(ABC):
    """One search filter. Every subclass answers the same question: does this flat pass?"""

    def __init__(self, name: str):
        self._name = name

    @property
    def name(self) -> str:
        """The name used by 'skip' and by the relaxation report, e.g. 'town'."""
        return self._name

    @abstractmethod
    def matches(self, transaction: Transaction) -> bool:
        """True if the transaction satisfies this criterion."""


class MembershipCriterion(Criterion):
    """Passes when the transaction's value is one of the allowed values."""

    def __init__(self, name: str, allowed: list[str]):
        super().__init__(name)
        self._allowed = set(allowed)

    @abstractmethod
    def _value(self, transaction: Transaction) -> str:
        """Which field of the transaction to check."""

    def matches(self, transaction: Transaction) -> bool:
        return self._value(transaction) in self._allowed


class RangeCriterion(Criterion):
    """Passes when one number lies between low and high (None = no limit, inclusive)."""

    def __init__(self, name: str, low: Optional[float], high: Optional[float]):
        super().__init__(name)
        self._low = low
        self._high = high

    @abstractmethod
    def _value(self, transaction: Transaction) -> float:
        """Which number of the transaction to check."""

    def matches(self, transaction: Transaction) -> bool:
        value = self._value(transaction)
        if self._low is not None and value < self._low:
            return False
        if self._high is not None and value > self._high:
            return False
        return True
