"""Rule 2: No matches."""

from ..base import LabelRule
from ..context import AssessmentContext


class NoMatchesRule(LabelRule):
    """Rule 2: zero matching sales."""

    @property
    def label(self) -> str:
        return "No matches"

    def applies(self, context: AssessmentContext) -> bool:
        return context.match_count == 0
