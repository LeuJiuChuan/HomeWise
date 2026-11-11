"""Rule 5: Low confidence."""

from ...settings import LOW_CONFIDENCE
from ..base import LabelRule
from ..context import AssessmentContext


class LowConfidenceRule(LabelRule):
    """Rule 5: the AI failed or confidence is below 0.50."""

    @property
    def label(self) -> str:
        return "Low confidence"

    def applies(self, context: AssessmentContext) -> bool:
        return context.ai_failed or context.confidence < LOW_CONFIDENCE
