"""Rule (ABC): something that applies or not to a context."""

from abc import ABC, abstractmethod

from ..context import AssessmentContext


class Rule(ABC):
    """A business rule: does it apply to this search?"""

    @abstractmethod
    def applies(self, context: AssessmentContext) -> bool:
        """True when the rule's condition holds."""
