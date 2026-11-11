"""FlagRule (ABC): a rule that, if it applies, adds a warning."""

from abc import abstractmethod

from .rule import Rule


class FlagRule(Rule):
    """A rule that adds a warning when it applies, alongside any label."""

    @property
    @abstractmethod
    def message(self) -> str:
        """The warning shown to the buyer."""
