"""LabelRule (ABC): a rule that, if it applies, names the outcome label."""

from abc import abstractmethod

from .rule import Rule


class LabelRule(Rule):
    """A rule that sets the outcome label when it applies."""

    @property
    @abstractmethod
    def label(self) -> str:
        """The label shown to the buyer."""
