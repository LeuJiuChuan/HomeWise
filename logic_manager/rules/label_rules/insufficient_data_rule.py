"""Rule 3: Insufficient data."""

from ...settings import THIN_EVIDENCE_COUNT
from ..base import LabelRule
from ..context import AssessmentContext


class InsufficientDataRule(LabelRule):
    """Rule 3: 1 to 4 matching sales, too few to judge."""

    @property
    def label(self) -> str:
        return "Insufficient data"

    def applies(self, context: AssessmentContext) -> bool:
        return context.match_count < THIN_EVIDENCE_COUNT
