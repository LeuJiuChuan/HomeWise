"""Rule 6: Achievable."""

from ...settings import HIGH_CONFIDENCE, WELL_SUPPORTED_COUNT
from ..base import LabelRule
from ..context import AssessmentContext


class AchievableRule(LabelRule):
    """Rule 6: 20+ matching sales and confidence 0.70 or above."""

    @property
    def label(self) -> str:
        return "Achievable"

    def applies(self, context: AssessmentContext) -> bool:
        return context.match_count >= WELL_SUPPORTED_COUNT and context.confidence >= HIGH_CONFIDENCE
