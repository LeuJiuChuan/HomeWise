"""Rule 1: Budget unrealistic."""

from ...settings import HIGH_CONFIDENCE, THIN_EVIDENCE_COUNT
from ..base import LabelRule
from ..context import AssessmentContext


class BudgetUnrealisticRule(LabelRule):
    """Rule 1 (multi-condition): few matches AND price is the binding constraint AND high confidence."""

    @property
    def label(self) -> str:
        return "Budget unrealistic"

    def applies(self, context: AssessmentContext) -> bool:
        return (context.match_count < THIN_EVIDENCE_COUNT
                and context.binding == "price"
                and context.confidence >= HIGH_CONFIDENCE)
